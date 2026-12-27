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


# Compact BC2 codec: built-in HDSS grammar dict + LEB128 varints + zlib + base64url.
BC2_PREFIX = "HDSS/BC2:"
BUILTIN_TOKENS: tuple[str, ...] = (
    NEWLINE, TAB, " ", "->", "=>", "::", "==", "!=", "<=", ">=",
    "<", ">", "(", ")", "{", "}", "[", "]", ",", ":", ".", '"',
    "?", "!", "&", "%", "|", "~", "@", "$", "/", "-", "=", "_",
    "exit", "true", "false", "string", "int32", "int64", "float",
    "bool", "boolean", "Domain", "IO", "Surface", "Region", "Stack",
    "Cluster", "Scroll", "Field", "PrimaryAction", "DestructiveAction",
    "Link", "Alert", "Text", "Icon", "Badge", "Body", "ClientEvent",
    "ServerEvent", "Event", "Payload", "Service", "Ingress", "Egress",
    "Channel", "Transport", "Charset", "WebSocket", "network", "pcb",
    "bus", "serial", "signal", "mTLS", "TLS", "JSON", "Proto", "CAN",
    "Modbus", "HL7", "CCSDS", "CBOR", "OSC", "density", "compact",
    "comfortable", "flow", "breakpoint", "narrow", "bind", "label",
    "mask", "on", "target", "danger", "warning", "success", "info",
    "heading", "brand", "center", "stretch", "V", "H",
)


def _encode_varint(n: int) -> bytes:
    if n < 0:
        raise ValueError("varint must be non-negative")
    out = bytearray()
    while True:
        byte = n & 0x7F
        n >>= 7
        if n:
            out.append(byte | 0x80)
        else:
            out.append(byte)
            return bytes(out)


def _decode_varint(buf: bytes, pos: int) -> tuple[int, int]:
    shift = 0
    val = 0
    while True:
        if pos >= len(buf):
            raise ValueError("Truncated varint in BC2 stream")
        b = buf[pos]
        pos += 1
        val |= (b & 0x7F) << shift
        if not (b & 0x80):
            return val, pos
        shift += 7


def serialize_bc2(dictionary: list[str], payloads: list[list[int]]) -> str:
    """Serialize bytecode using built-in grammar dict + LEB128 varints + zlib + base64url."""
    import base64
    import zlib

    builtin_index = {tok: i for i, tok in enumerate(BUILTIN_TOKENS)}
    extras: list[str] = []
    remap: dict[int, int] = {}
    for old_idx, tok in enumerate(dictionary):
        if tok in builtin_index:
            remap[old_idx] = builtin_index[tok]
        else:
            remap[old_idx] = len(BUILTIN_TOKENS) + len(extras)
            extras.append(tok)

    raw = bytearray()
    extras_bytes = json.dumps(extras, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    raw.extend(_encode_varint(len(extras_bytes)))
    raw.extend(extras_bytes)
    raw.extend(_encode_varint(len(payloads)))
    for entry in payloads:
        raw.extend(_encode_varint(len(entry)))
        for idx in entry:
            raw.extend(_encode_varint(remap[idx]))

    compressed = zlib.compress(bytes(raw), level=9)
    return BC2_PREFIX + base64.urlsafe_b64encode(compressed).decode("ascii") + "\n"


def parse_bc2(text: str) -> tuple[list[str], list[list[int]]]:
    """Decode a BC2-encoded bytecode string back into (dictionary, payloads)."""
    import base64
    import zlib

    stripped = text.strip()
    if not stripped.startswith(BC2_PREFIX):
        raise ValueError("Missing HDSS/BC2 prefix")
    raw = zlib.decompress(base64.urlsafe_b64decode(stripped[len(BC2_PREFIX) :].encode("ascii")))
    pos = 0
    extras_len, pos = _decode_varint(raw, pos)
    extras = json.loads(raw[pos : pos + extras_len].decode("utf-8"))
    pos += extras_len
    dictionary = list(BUILTIN_TOKENS) + extras
    payload_count, pos = _decode_varint(raw, pos)
    payloads: list[list[int]] = []
    for _ in range(payload_count):
        item_count, pos = _decode_varint(raw, pos)
        items: list[int] = []
        for _ in range(item_count):
            idx, pos = _decode_varint(raw, pos)
            items.append(idx)
        payloads.append(items)
    return dictionary, payloads
