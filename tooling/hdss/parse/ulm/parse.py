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
FORBIDDEN_UIM_UIO = re.compile(r"(::|&\w|\]\s*>\s*(Stack|Grid|Cluster))")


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
        raise ParseError("Missing <Domain:...> declaration", path=path, line=1)

    if FORBIDDEN_UIM_UIO.search(source):
        raise ParseError("ULM source contains forbidden UIO/UIM operators", path=path)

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

    return UlmFile(
        domain=domain,
        span=SourceSpan(1, 1),
        events=events,
        payloads=payloads,
        payload_fields=payload_fields,
        services=services,
        entities=entities,
        source=source,
        path=path,
    )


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
