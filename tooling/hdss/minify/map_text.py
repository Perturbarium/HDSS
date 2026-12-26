from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from hdss.bundle.wire import (
    WIRE_MINIFIED,
    WIRE_SOURCE,
    detect_map_wire,
    map_wire,
    map_wire_for_hdss_map,
)
MAP_REPLACEMENTS_START = "<<R>>"
_OPAQUE_BASE = 0xE000
_OPAQUE_LIMIT = 0xF8FF


def _is_opaque_token(token: str) -> bool:
    if not token:
        return False
    code = ord(token[0])
    return _OPAQUE_BASE <= code <= _OPAQUE_LIMIT


@dataclass
class MapRecordEntry:
    path: str
    subset: str
    encoding_was: str = "source"
    encoding_now: str = "source"
    source_digest: str = ""
    minified_digest: str = ""


@dataclass
class MapSourceEntry:
    path: str
    subset: str
    body: str


@dataclass
class MapSymbolEntry:
    path: str
    subset: str
    token: str
    original: str


def resolve_record_path(record_path: str, hdss_map: HdssMap) -> str:
    for symbol in hdss_map.symbols:
        if symbol.token == record_path:
            return symbol.original
    return record_path


@dataclass
class HdssMap:
    package_id: str = ""
    aio: str = ""
    aio_digest: str = ""
    records: list[MapRecordEntry] = field(default_factory=list)
    sources: list[MapSourceEntry] = field(default_factory=list)
    symbols: list[MapSymbolEntry] = field(default_factory=list)


def unique_symbols(symbols: list[MapSymbolEntry]) -> list[MapSymbolEntry]:
    by_token: dict[str, MapSymbolEntry] = {}
    for symbol in symbols:
        if not symbol.token:
            continue
        existing = by_token.get(symbol.token)
        if existing is None or len(symbol.original) > len(existing.original):
            by_token[symbol.token] = symbol
    return list(by_token.values())


def emit_stub_map(package_id: str, aio_name: str, aio_digest: str) -> str:
    markers = map_wire(WIRE_SOURCE)
    return (
        f"{markers.map_start}\n"
        f"package_id: {package_id}\n"
        f"aio: {aio_name}\n"
        f"aio_digest: {aio_digest}\n"
        f"{markers.map_end}\n"
    )


def serialize_map(hdss_map: HdssMap, *, wire: str | None = None) -> str:
    resolved = wire if wire is not None else map_wire_for_hdss_map(hdss_map)
    markers = map_wire(resolved)
    lines = [
        markers.map_start,
        f"package_id: {hdss_map.package_id}",
        f"aio: {hdss_map.aio}",
        f"aio_digest: {hdss_map.aio_digest}",
    ]
    if resolved == WIRE_MINIFIED and hdss_map.symbols:
        pairs = [
            [symbol.token, symbol.original]
            for symbol in unique_symbols(hdss_map.symbols)
            if _is_opaque_token(symbol.token)
        ]
        lines.extend(
            [
                MAP_REPLACEMENTS_START,
                json.dumps(pairs, ensure_ascii=False, separators=(",", ":")),
                markers.map_end,
            ]
        )
        return "\n".join(lines) + "\n"

    lines.append("")
    for rec in hdss_map.records:
        lines.extend(
            [
                markers.map_record,
                f"path: {rec.path}",
                f"subset: {rec.subset}",
                f"encoding_was: {rec.encoding_was}",
                f"encoding_now: {rec.encoding_now}",
                f"source_digest: {rec.source_digest}",
                f"minified_digest: {rec.minified_digest}",
                "",
            ]
        )
    for src in hdss_map.sources:
        lines.extend(
            [
                markers.map_source,
                f"path: {src.path}",
                f"subset: {src.subset}",
                markers.body_start,
                src.body.rstrip("\n"),
                markers.record_end,
                "",
            ]
        )
    for sym in hdss_map.symbols:
        lines.extend(
            [
                markers.map_symbol,
                f"token: {sym.token}",
                f"original: {sym.original}",
                "",
            ]
        )
    lines.append(markers.map_end)
    return "\n".join(lines) + "\n"


def _parse_header(text: str, markers) -> tuple[HdssMap, str]:
    hdss_map = HdssMap()
    if markers.map_start not in text:
        raise ValueError("Missing map start")
    pos = text.find(markers.map_start) + len(markers.map_start)
    if pos < len(text) and text[pos] == "\n":
        pos += 1
    rest = text[pos:]
    header_end = rest.find(MAP_REPLACEMENTS_START)
    if header_end < 0:
        header_end = rest.find(markers.map_end)
    if header_end < 0:
        header_end = len(rest)
    header = rest[:header_end]
    for line in header.splitlines():
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        key = key.strip()
        value = value.strip()
        if key == "package_id":
            hdss_map.package_id = value
        elif key == "aio":
            hdss_map.aio = value
        elif key == "aio_digest":
            hdss_map.aio_digest = value
    return hdss_map, rest[header_end:]


def parse_map(text: str) -> HdssMap:
    wire = detect_map_wire(text)
    markers = map_wire(wire)
    hdss_map, rest = _parse_header(text, markers)

    if rest.lstrip().startswith(MAP_REPLACEMENTS_START):
        payload = rest.lstrip()[len(MAP_REPLACEMENTS_START) :]
        if payload.startswith("\n"):
            payload = payload[1:]
        end = payload.find(f"\n{markers.map_end}")
        if end < 0:
            end = payload.find(markers.map_end)
        if end < 0:
            raise ValueError("Malformed .map: missing end marker")
        pairs = json.loads(payload[:end].strip())
        if not isinstance(pairs, list):
            raise ValueError("Map replacements must be a JSON array")
        hdss_map.symbols = [
            MapSymbolEntry(path="", subset="", token=token, original=original)
            for token, original in pairs
        ]
        return hdss_map

    while rest:
        rest = rest.lstrip("\n")
        if not rest or rest.startswith(markers.map_end):
            break
        if rest.startswith(markers.map_record):
            chunk, rest = _take_until_section(rest, markers.map_record, markers)
            kv = _parse_kv_block(chunk[len(markers.map_record) :])
            hdss_map.records.append(
                MapRecordEntry(
                    path=kv.get("path", ""),
                    subset=kv.get("subset", ""),
                    encoding_was=kv.get("encoding_was", "source"),
                    encoding_now=kv.get("encoding_now", "source"),
                    source_digest=kv.get("source_digest", ""),
                    minified_digest=kv.get("minified_digest", ""),
                )
            )
        elif rest.startswith(markers.map_source):
            entry, rest = _parse_source_section(rest, markers)
            hdss_map.sources.append(entry)
        elif rest.startswith(markers.map_symbol):
            chunk, rest = _take_until_section(rest, markers.map_symbol, markers)
            kv = _parse_kv_block(chunk[len(markers.map_symbol) :])
            hdss_map.symbols.append(
                MapSymbolEntry(
                    path=kv.get("path", ""),
                    subset=kv.get("subset", ""),
                    token=kv.get("token", ""),
                    original=kv.get("original", ""),
                )
            )
        else:
            break

    return hdss_map


def _parse_kv_block(block: str) -> dict[str, str]:
    kv: dict[str, str] = {}
    for line in block.splitlines():
        if ":" in line and not _is_section_line(line):
            key, value = line.split(":", 1)
            kv[key.strip()] = value.strip()
    return kv


def _is_section_line(line: str) -> bool:
    stripped = line.strip()
    return stripped.startswith("<<<") or stripped.startswith("<<")


def _take_until_section(text: str, current: str, markers) -> tuple[str, str]:
    start = len(current)
    section_markers = [
        markers.map_record,
        markers.map_source,
        markers.map_symbol,
        markers.map_end,
    ]
    rest = text[start:]
    positions = [rest.find(marker) for marker in section_markers if rest.find(marker) > 0]
    if not positions:
        return text, ""
    end = min(positions)
    return text[: start + end], rest[end:]


def _parse_source_section(text: str, markers) -> tuple[MapSourceEntry, str]:
    after = text[len(markers.map_source) :]
    if after.startswith("\n"):
        after = after[1:]
    path = ""
    subset = ""
    lines = after.splitlines()
    index = 0
    while index < len(lines):
        line = lines[index]
        if line.startswith(markers.body_start):
            break
        if line.startswith("path:"):
            path = line.split(":", 1)[1].strip()
        elif line.startswith("subset:"):
            subset = line.split(":", 1)[1].strip()
        index += 1
    body_lines: list[str] = []
    index += 1
    while index < len(lines):
        if lines[index] == markers.record_end:
            break
        body_lines.append(lines[index])
        index += 1
    body = "\n".join(body_lines)
    if body_lines:
        body += "\n"
    remainder = "\n".join(lines[index + 1 :]) if index + 1 < len(lines) else ""
    return MapSourceEntry(path=path, subset=subset, body=body), remainder


def load_map(path: Path) -> HdssMap:
    return parse_map(path.read_text(encoding="utf-8"))


def save_map(hdss_map: HdssMap, path: Path) -> None:
    path.write_text(serialize_map(hdss_map), encoding="utf-8")
