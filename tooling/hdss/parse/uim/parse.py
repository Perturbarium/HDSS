from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from hdss.parse.common import ParseError, SourceSpan

SURFACE_RE = re.compile(r"^<Surface:(?P<name>[A-Za-z_][A-Za-z0-9_]*)>")
REGION_HEADER_RE = re.compile(
    r"^\[Region:(?P<name>[A-Za-z_][A-Za-z0-9_]*)\]\s*>\s*(?P<primitive>[A-Za-z_]+)\((?P<args>[^)]*)\)"
)
DIRECTIVE_RE = re.compile(r"^@(?P<name>[A-Za-z_]+)\((?P<args>[^)]*)\)")
BREAKPOINT_RE = re.compile(r"^@breakpoint\((?P<name>[^)]+)\)\s*~\s*\{")
SLOT_AFFORDANCE_RE = re.compile(
    r"^&(?P<slot>[A-Za-z_][A-Za-z0-9_]*)\s+!(?P<role>[A-Za-z_]+)\((?P<props>[^)]*)\)(?:\s+(?P<text>\"[^\"]*\"))?"
)
SLOT_PRESENTATION_RE = re.compile(
    r"^&(?P<slot>[A-Za-z_][A-Za-z0-9_]*)\s+%(?P<ptype>[A-Za-z_]+)\((?P<args>[^)]*)\)(?:\s+(?P<text>\"[^\"]*\"))?"
)
GUARDED_RE = re.compile(
    r"^\?(?P<guard>.+?)\s*=>\s*&(?P<slot>[A-Za-z_][A-Za-z0-9_]*)\s+%(?P<ptype>[A-Za-z_]+)\((?P<args>[^)]*)\)(?:\s+(?P<text>\"[^\"]*\"))?(?:\s+bind:\s*(?P<bind>[^\n]+))?"
)
PIPE_RE = re.compile(r"^\|\s*$")


@dataclass
class UimSurface:
    name: str
    span: SourceSpan
    directives: list[dict[str, Any]] = field(default_factory=list)
    regions: list[Any] = field(default_factory=list)
    breakpoints: list[Any] = field(default_factory=list)


@dataclass
class UimRegion:
    name: str
    primitive: str
    primitive_args: list[Any]
    children: list[Any]
    span: SourceSpan | None = None


@dataclass
class UimSlot:
    name: str
    presentation: dict[str, Any] | None = None
    affordance: dict[str, Any] | None = None
    text: str | None = None
    guard: str | None = None


@dataclass
class UimFile:
    surface: UimSurface
    path: str | None = None
    source: str = ""


def _parse_args(args_text: str) -> list[dict[str, Any]]:
    if not args_text.strip():
        return []
    args: list[dict[str, Any]] = []
    for part in _split_args(args_text):
        if ":" in part:
            name, value = part.split(":", 1)
            args.append({"name": name.strip(), "value": value.strip()})
        else:
            args.append({"name": None, "value": part.strip()})
    return args


def _split_args(text: str) -> list[str]:
    parts: list[str] = []
    current: list[str] = []
    depth = 0
    in_string = False
    for ch in text:
        if ch == '"':
            in_string = not in_string
        if not in_string:
            if ch in "(<[":
                depth += 1
            elif ch in ")>]":
                depth = max(0, depth - 1)
            elif ch == "," and depth == 0:
                parts.append("".join(current).strip())
                current = []
                continue
        current.append(ch)
    if current:
        parts.append("".join(current).strip())
    return parts


def _parse_props(props_text: str) -> list[dict[str, Any]]:
    props = _parse_args(props_text)
    for prop in props:
        val = prop.get("value")
        if isinstance(val, str):
            prop["value"] = val.strip('"')
    return props


def _strip_quotes(text: str | None) -> str | None:
    if text is None:
        return None
    text = text.strip()
    if text.startswith('"') and text.endswith('"'):
        return text[1:-1]
    return text


def _find_matching_brace(lines: list[str], start: int) -> int:
    depth = 0
    for i in range(start, len(lines)):
        depth += lines[i].count("{")
        depth -= lines[i].count("}")
        if i > start and depth <= 0:
            return i
    return len(lines) - 1


def _parse_region_block(lines: list[str], start: int, end: int) -> list[Any]:
    children: list[Any] = []
    i = start
    while i <= end:
        line = lines[i].strip()
        if not line or line.startswith("#") or PIPE_RE.match(line):
            i += 1
            continue
        region_match = REGION_HEADER_RE.match(line)
        if region_match:
            block_end = _find_matching_brace(lines, i)
            inner_start = i + 1
            inner_end = block_end - 1
            args = _parse_args(region_match.group("args"))
            flat_args = [a["value"] if a["name"] is None else a for a in args]
            child_region = UimRegion(
                name=region_match.group("name"),
                primitive=region_match.group("primitive"),
                primitive_args=flat_args,
                children=_parse_region_block(lines, inner_start, inner_end),
            )
            children.append(child_region)
            i = block_end + 1
            continue
        guard_match = GUARDED_RE.match(line)
        if guard_match:
            children.append(
                UimSlot(
                    name=guard_match.group("slot"),
                    guard=guard_match.group("guard").strip(),
                    presentation={
                        "type": guard_match.group("ptype"),
                        "args": _parse_args(guard_match.group("args") or ""),
                    },
                    text=_strip_quotes(guard_match.group("text")),
                )
            )
            i += 1
            continue
        slot_aff = SLOT_AFFORDANCE_RE.match(line)
        if slot_aff:
            children.append(
                UimSlot(
                    name=slot_aff.group("slot"),
                    affordance={
                        "role": slot_aff.group("role"),
                        "props": _parse_props(slot_aff.group("props")),
                    },
                    text=_strip_quotes(slot_aff.group("text")),
                )
            )
            i += 1
            continue
        slot_pres = SLOT_PRESENTATION_RE.match(line)
        if slot_pres:
            children.append(
                UimSlot(
                    name=slot_pres.group("slot"),
                    presentation={
                        "type": slot_pres.group("ptype"),
                        "args": _parse_args(slot_pres.group("args") or ""),
                    },
                    text=_strip_quotes(slot_pres.group("text")),
                )
            )
            i += 1
            continue
        i += 1
    return children


def parse_uim(source: str, path: str | None = None) -> UimFile:
    lines = source.splitlines()
    surface_name = ""
    directives: list[dict[str, Any]] = []
    regions: list[UimRegion] = []
    breakpoints: list[list[dict[str, Any]]] = []

    i = 0
    while i < len(lines):
        line = lines[i].strip()
        if not line or line.startswith("#"):
            i += 1
            continue
        surface_match = SURFACE_RE.match(line)
        if surface_match:
            surface_name = surface_match.group("name")
            i += 1
            continue
        directive_match = DIRECTIVE_RE.match(line)
        if directive_match and not BREAKPOINT_RE.match(line):
            directives.append(
                {
                    "name": directive_match.group("name"),
                    "args": _parse_args(directive_match.group("args")),
                }
            )
            i += 1
            continue
        bp_match = BREAKPOINT_RE.match(line)
        if bp_match:
            block_end = _find_matching_brace(lines, i)
            bp_directives: list[dict[str, Any]] = []
            for j in range(i + 1, block_end):
                inner = lines[j].strip()
                inner_dir = DIRECTIVE_RE.match(inner)
                if inner_dir:
                    bp_directives.append(
                        {
                            "name": inner_dir.group("name"),
                            "args": _parse_args(inner_dir.group("args")),
                        }
                    )
            breakpoints.append(bp_directives)
            i = block_end + 1
            continue
        region_match = REGION_HEADER_RE.match(line)
        if region_match:
            block_end = _find_matching_brace(lines, i)
            args = _parse_args(region_match.group("args"))
            flat_args = [a["value"] if a["name"] is None else a for a in args]
            region = UimRegion(
                name=region_match.group("name"),
                primitive=region_match.group("primitive"),
                primitive_args=flat_args,
                children=_parse_region_block(lines, i + 1, block_end - 1),
            )
            regions.append(region)
            i = block_end + 1
            continue
        i += 1

    if not surface_name:
        raise ParseError("Missing <Surface:...> declaration", path=path)

    surface = UimSurface(
        name=surface_name,
        span=SourceSpan(1, 1),
        directives=directives,
        regions=regions,
        breakpoints=breakpoints,
    )
    return UimFile(surface=surface, path=path, source=source)
