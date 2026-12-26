from __future__ import annotations

from dataclasses import dataclass

from hdss.bundle.constants import (
    BODY_START,
    MAP_END,
    MAP_RECORD,
    MAP_SOURCE,
    MAP_START,
    MAP_SYMBOL,
    MIN_BODY_START,
    MIN_DICT_START,
    MIN_MAP_END,
    MIN_MAP_RECORD,
    MIN_MAP_SOURCE,
    MIN_MAP_START,
    MIN_MAP_SYMBOL,
    MIN_RECORD_END,
    MIN_RECORD_START,
    RECORD_END,
    RECORD_START,
)

WIRE_SOURCE = "source"
WIRE_MINIFIED = "minified"

MINIFIED_ENCODINGS = frozenset({"minified", "bytecode"})


@dataclass(frozen=True)
class AioWire:
    record_start: str
    body_start: str
    record_end: str


@dataclass(frozen=True)
class MapWire:
    map_start: str
    map_end: str
    map_record: str
    map_source: str
    map_symbol: str
    body_start: str
    record_end: str


def is_minified_encoding(encoding: str) -> bool:
    return encoding in MINIFIED_ENCODINGS


def is_bytecode_encoding(encoding: str) -> bool:
    return encoding == "bytecode"


def normalize_record_encoding(encoding: str) -> str:
    if encoding in MINIFIED_ENCODINGS:
        return encoding
    return encoding


def aio_wire(name: str) -> AioWire:
    if name == WIRE_MINIFIED:
        return AioWire(MIN_RECORD_START, MIN_BODY_START, MIN_RECORD_END)
    return AioWire(RECORD_START, BODY_START, RECORD_END)


def map_wire(name: str) -> MapWire:
    if name == WIRE_MINIFIED:
        return MapWire(
            MIN_MAP_START,
            MIN_MAP_END,
            MIN_MAP_RECORD,
            MIN_MAP_SOURCE,
            MIN_MAP_SYMBOL,
            MIN_BODY_START,
            MIN_RECORD_END,
        )
    return MapWire(
        MAP_START,
        MAP_END,
        MAP_RECORD,
        MAP_SOURCE,
        MAP_SYMBOL,
        BODY_START,
        RECORD_END,
    )


def detect_aio_wire(text: str) -> str:
    from hdss.minify.dict_codec import is_bytecode_two_line_file

    stripped = text.lstrip()
    if is_bytecode_two_line_file(text):
        return WIRE_MINIFIED
    if stripped.startswith(MIN_DICT_START) or stripped.startswith(MIN_RECORD_START):
        return WIRE_MINIFIED
    return WIRE_SOURCE


def detect_map_wire(text: str) -> str:
    if text.lstrip().startswith(MIN_MAP_START):
        return WIRE_MINIFIED
    return WIRE_SOURCE


def aio_wire_for_records(records) -> str:
    for record in records:
        if record.path != "@manifest" and is_minified_encoding(record.encoding):
            return WIRE_MINIFIED
    return WIRE_SOURCE


def map_wire_for_hdss_map(hdss_map) -> str:
    if hdss_map.symbols or hdss_map.sources:
        return WIRE_MINIFIED
    return WIRE_SOURCE
