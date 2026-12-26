from __future__ import annotations

import json
import re

from hdss.bundle.constants import MIN_DICT_END, MIN_DICT_START
from hdss.minify.obfuscate import is_opaque_char

NEWLINE = "\n"
TAB = "\t"

_TWO_CHAR_OPS = frozenset({"==", "!=", "::", "->", "=>", "<=", ">=", "&&", "||"})


def tokenize(text: str) -> list[str]:
    tokens: list[str] = []
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if ch == NEWLINE:
            tokens.append(NEWLINE)
            i += 1
            continue
        if ch == TAB:
            tokens.append(TAB)
            i += 1
            continue
        if ch == " ":
            tokens.append(" ")
            i += 1
            continue
        if ch == "\r":
            i += 1
            continue
        if is_opaque_char(ch):
            tokens.append(ch)
            i += 1
            continue
        if ch.isalnum() or ch == "_":
            j = i
            while j < n and (text[j].isalnum() or text[j] == "_"):
                j += 1
            tokens.append(text[i:j])
            i = j
            continue
        two = text[i : i + 2]
        if two in _TWO_CHAR_OPS:
            tokens.append(two)
            i += 2
            continue
        tokens.append(ch)
        i += 1
    return tokens


def _validate_dictionary(dictionary: list[str]) -> None:
    if len(dictionary) < 2 or dictionary[0] != NEWLINE or dictionary[1] != TAB:
        raise ValueError("Bytecode dictionary must begin with newline (0) and tab (1)")


def build_shared_dictionary(texts: list[str]) -> tuple[list[str], list[list[int]]]:
    dictionary = [NEWLINE, TAB]
    index_of = {NEWLINE: 0, TAB: 1}
    all_indexes: list[list[int]] = []
    for text in texts:
        indexes: list[int] = []
        for token in tokenize(text):
            idx = index_of.get(token)
            if idx is None:
                idx = len(dictionary)
                index_of[token] = idx
                dictionary.append(token)
            indexes.append(idx)
        all_indexes.append(indexes)
    return dictionary, all_indexes


def serialize_file_dictionary(dictionary: list[str]) -> str:
    _validate_dictionary(dictionary)
    return json.dumps(dictionary, ensure_ascii=False, separators=(",", ":"))


def parse_file_dictionary(line: str) -> list[str]:
    dictionary = json.loads(line)
    if not isinstance(dictionary, list):
        raise ValueError("Bytecode dictionary must be a JSON array")
    _validate_dictionary(dictionary)
    return dictionary


def encode_indexes(indexes: list[int]) -> str:
    return json.dumps(indexes, separators=(",", ":"))


def decode_indexes(dictionary: list[str], body: str) -> str:
    _validate_dictionary(dictionary)
    indexes = json.loads(body.strip())
    if not isinstance(indexes, list):
        raise ValueError("Bytecode body must be a JSON index array")
    return "".join(dictionary[i] for i in indexes)


def is_bytecode_two_line_file(text: str) -> bool:
    lines = [line for line in text.splitlines() if line.strip()]
    return (
        len(lines) == 2
        and lines[0].startswith("[")
        and lines[1].startswith("[")
    )


def serialize_bytecode_file(dictionary: list[str], payloads: list[list[int]]) -> str:
    _validate_dictionary(dictionary)
    return (
        serialize_file_dictionary(dictionary)
        + "\n"
        + json.dumps(payloads, ensure_ascii=False, separators=(",", ":"))
        + "\n"
    )


def parse_bytecode_file(text: str) -> tuple[list[str], list[list[int]]]:
    lines = [line for line in text.splitlines() if line.strip()]
    if len(lines) != 2:
        raise ValueError("Bytecode .aio must be exactly two non-empty lines")
    dictionary = parse_file_dictionary(lines[0])
    payloads = json.loads(lines[1])
    if not isinstance(payloads, list):
        raise ValueError("Bytecode .aio line 2 must be a JSON array")
    for entry in payloads:
        if not isinstance(entry, list):
            raise ValueError("Bytecode .aio line 2 must be an array of index arrays")
    return dictionary, payloads


def wrap_aio_dictionary(dictionary: list[str]) -> str:
    return f"{MIN_DICT_START}\n{serialize_file_dictionary(dictionary)}\n{MIN_DICT_END}\n"


def split_aio_dictionary(text: str) -> tuple[list[str] | None, str]:
    if is_bytecode_two_line_file(text):
        return None, text
    if not text.startswith(MIN_DICT_START):
        return None, text
    rest = text[len(MIN_DICT_START) :]
    if rest.startswith("\n"):
        rest = rest[1:]
    end_marker = f"\n{MIN_DICT_END}"
    end = rest.find(end_marker)
    if end < 0:
        raise ValueError("Malformed .aio: missing dictionary end marker")
    dictionary = parse_file_dictionary(rest[:end])
    remainder = rest[end + len(end_marker) :]
    if remainder.startswith("\n"):
        remainder = remainder[1:]
    return dictionary, remainder


def dict_compress(text: str) -> str:
    """Per-body compression (legacy); prefer file-level shared dictionary."""
    dictionary, indexes_list = build_shared_dictionary([text])
    return f"{serialize_file_dictionary(dictionary)}\n{encode_indexes(indexes_list[0])}"


def dict_decompress(text: str) -> str:
    body = text.strip("\n")
    if not body:
        return ""
    newline = body.find("\n")
    if newline < 0:
        return decode_indexes(parse_file_dictionary(body), body)
    dictionary = parse_file_dictionary(body[:newline])
    return decode_indexes(dictionary, body[newline + 1 :])


def is_bytecode_body(text: str) -> bool:
    stripped = text.strip()
    return stripped.startswith("[") and stripped.endswith("]")


def encode_text_with_dictionary(dictionary: list[str], text: str) -> str:
    index_of = {word: idx for idx, word in enumerate(dictionary)}
    indexes: list[int] = []
    for token in tokenize(text):
        idx = index_of.get(token)
        if idx is None:
            idx = len(dictionary)
            index_of[token] = idx
            dictionary.append(token)
        indexes.append(idx)
    return encode_indexes(indexes)
