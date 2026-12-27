from __future__ import annotations

import re
from dataclasses import dataclass, field

from hdss.parse.common import ParseError, SourceSpan

DOMAIN_RE = re.compile(r"^<Domain:(?P<name>[A-Za-z_][A-Za-z0-9_]*)>")
EVENT_RE = re.compile(
    r"\[(?P<kind>ClientEvent|ServerEvent|Event):(?P<name>[A-Za-z_][A-Za-z0-9_]*)\]"
)
PAYLOAD_RE = re.compile(r"\[Payload:(?P<name>[A-Za-z_][A-Za-z0-9_]*)")
PAYLOAD_FIELDS_RE = re.compile(
    r"\[Payload:(?P<name>[A-Za-z_][A-Za-z0-9_]*)\((?P<args>[^)]*)\)"
)
SERVICE_RE = re.compile(r"!<Service:(?P<name>[A-Za-z_][A-Za-z0-9_]*)>")
ENTITY_RE = re.compile(r"<(?P<kind>[A-Za-z_][A-Za-z0-9_]*):(?P<name>[A-Za-z_][A-Za-z0-9_]*)>")
FORBIDDEN_UIM_UIO = re.compile(
    r"(::|(?<![&A-Za-z0-9_])&[A-Za-z_]\w*|\]\s*>\s*(Stack|Grid|Cluster)\b)"
)
CONST_SINGLE_RE = re.compile(
    r"^const\s+(?P<name>[A-Za-z_][A-Za-z0-9_]*)\s*=\s*(?P<value>.+?)\s*$"
)
CONST_ASSIGN_RE = re.compile(
    r"^(?P<name>[A-Za-z_][A-Za-z0-9_]*)\s*=\s*(?P<value>.+?)\s*$"
)
CONST_BLOCK_OPEN_RE = re.compile(r"^const\s*\{(?P<inline>.*)$")
ENUM_OPEN_RE = re.compile(
    r"^enum\s+(?P<name>[A-Za-z_][A-Za-z0-9_]*)\s*\{(?P<inline>.*)$"
)
IDENT_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


def strip_ulm_strings_and_comment(line: str) -> str:
    """Replace double-quoted string contents with empty quotes and strip # comments."""
    out: list[str] = []
    in_str = False
    escaped = False
    for ch in line:
        if in_str:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_str = False
                out.append('"')
        else:
            if ch == "#":
                break
            if ch == '"':
                in_str = True
                out.append('"')
            else:
                out.append(ch)
    return "".join(out)


@dataclass
class UlmEvent:
    kind: str
    name: str
    source: str


@dataclass
class UlmFile:
    domain: str
    span: SourceSpan
    events: list[UlmEvent] = field(default_factory=list)
    payloads: set[str] = field(default_factory=set)
    payload_fields: dict[str, set[str]] = field(default_factory=dict)
    services: set[str] = field(default_factory=set)
    entities: set[str] = field(default_factory=set)
    constants: dict[str, str] = field(default_factory=dict)
    enums: dict[str, set[str]] = field(default_factory=dict)
    source: str = ""
    path: str | None = None


def parse_ulm(source: str, path: str | None = None) -> UlmFile:
    lines = source.splitlines()
    domain = ""
    for i, line in enumerate(lines, start=1):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        match = DOMAIN_RE.match(stripped)
        if match:
            domain = match.group("name")
            break
    if not domain:
        raise ParseError(
            "Missing <Domain:...> declaration",
            path=path,
            line=1,
            hint="Start every .ulm file with a root domain declaration, e.g.: <Domain:MySystem>",
        )

    for lineno, line in enumerate(lines, start=1):
        cleaned = strip_ulm_strings_and_comment(line)
        if FORBIDDEN_UIM_UIO.search(cleaned):
            raise ParseError(
                "ULM source contains forbidden UIO/UIM operators",
                path=path,
                line=lineno,
                hint="Keep frame IDs (::) in io/*.uio and layout/slot operators (&, > Stack/Grid/Cluster) in interface/*.uim.",
            )

    constants, enums = _extract_consts_and_enums(lines, path=path)

    events: list[UlmEvent] = []
    seen_events: set[str] = set()
    for match in EVENT_RE.finditer(source):
        key = f"{match.group('kind')}:{match.group('name')}"
        if key not in seen_events:
            seen_events.add(key)
            events.append(
                UlmEvent(
                    kind=match.group("kind"),
                    name=match.group("name"),
                    source=match.group(0),
                )
            )

    payloads = {m.group("name") for m in PAYLOAD_RE.finditer(source)}
    payload_fields: dict[str, set[str]] = {}
    for match in PAYLOAD_FIELDS_RE.finditer(source):
        payload_name = match.group("name")
        args_text = match.group("args")
        fields = _extract_payload_field_names(args_text)
        payload_fields.setdefault(payload_name, set()).update(fields)

    services = {m.group("name") for m in SERVICE_RE.finditer(source)}
    entities: set[str] = set()
    for match in ENTITY_RE.finditer(source):
        kind = match.group("kind")
        name = match.group("name")
        if kind not in ("Domain", "Service", "IO"):
            entities.add(name)
    for variants in enums.values():
        entities.update(variants)

    return UlmFile(
        domain=domain,
        span=SourceSpan(1, 1),
        events=events,
        payloads=payloads,
        payload_fields=payload_fields,
        services=services,
        entities=entities,
        constants=constants,
        enums=enums,
        source=source,
        path=path,
    )


def _extract_consts_and_enums(
    lines: list[str],
    *,
    path: str | None = None,
) -> tuple[dict[str, str], dict[str, set[str]]]:
    constants: dict[str, str] = {}
    enums: dict[str, set[str]] = {}
    i = 0
    while i < len(lines):
        stripped = strip_ulm_strings_and_comment(lines[i]).strip()
        if not stripped:
            i += 1
            continue

        single_const = CONST_SINGLE_RE.match(stripped)
        if single_const:
            constants[single_const.group("name")] = single_const.group("value").rstrip(",").strip()
            i += 1
            continue

        const_block = CONST_BLOCK_OPEN_RE.match(stripped)
        if const_block:
            inline = const_block.group("inline")
            if "}" in inline:
                body = inline.split("}", 1)[0]
                _parse_const_entries(body, constants, path=path, line=i + 1)
                i += 1
                continue
            if inline.strip():
                _parse_const_entries(inline, constants, path=path, line=i + 1)
            i += 1
            while i < len(lines):
                entry = strip_ulm_strings_and_comment(lines[i]).strip()
                if "}" in entry:
                    before = entry.split("}", 1)[0].strip()
                    if before:
                        _parse_const_entries(before, constants, path=path, line=i + 1)
                    i += 1
                    break
                if entry:
                    _parse_const_entries(entry, constants, path=path, line=i + 1)
                i += 1
            continue

        enum_open = ENUM_OPEN_RE.match(stripped)
        if enum_open:
            enum_name = enum_open.group("name")
            variants = enums.setdefault(enum_name, set())
            inline = enum_open.group("inline")
            if "}" in inline:
                body = inline.split("}", 1)[0]
                _parse_enum_entries(body, variants, path=path, line=i + 1)
                i += 1
                continue
            if inline.strip():
                _parse_enum_entries(inline, variants, path=path, line=i + 1)
            i += 1
            while i < len(lines):
                entry = strip_ulm_strings_and_comment(lines[i]).strip()
                if "}" in entry:
                    before = entry.split("}", 1)[0].strip()
                    if before:
                        _parse_enum_entries(before, variants, path=path, line=i + 1)
                    i += 1
                    break
                if entry:
                    _parse_enum_entries(entry, variants, path=path, line=i + 1)
                i += 1
            continue

        i += 1
    return constants, enums


def _parse_const_entries(
    text: str,
    constants: dict[str, str],
    *,
    path: str | None,
    line: int,
) -> None:
    for part in text.split(","):
        part = part.strip()
        if not part:
            continue
        match = CONST_ASSIGN_RE.match(part)
        if not match:
            raise ParseError(
                f"Invalid const entry: {part}",
                path=path,
                line=line,
                hint="Declare constants as 'NAME = value' inside a const { ... } block.",
            )
        constants[match.group("name")] = match.group("value").strip()


def _parse_enum_entries(
    text: str,
    variants: set[str],
    *,
    path: str | None,
    line: int,
) -> None:
    for part in re.split(r"[,\s]+", text.strip()):
        if not part:
            continue
        if not IDENT_RE.match(part):
            raise ParseError(
                f"Invalid enum variant: {part}",
                path=path,
                line=line,
                hint="Enum variants must be valid identifiers separated by newlines or commas.",
            )
        variants.add(part)


def _extract_payload_field_names(args_text: str) -> set[str]:
    names: set[str] = set()
    for part in args_text.split(","):
        part = part.strip()
        if not part or ":" not in part:
            continue
        name = part.split(":", 1)[0].strip()
        if name and name[0].isalpha():
            names.add(name)
    return names
