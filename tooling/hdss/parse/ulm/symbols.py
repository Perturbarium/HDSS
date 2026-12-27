from __future__ import annotations

from dataclasses import dataclass, field

from hdss.parse.ulm.parse import UlmEvent, UlmFile, parse_ulm

__all__ = ["UlmSymbols", "extract_ulm_symbols", "parse_ulm"]


@dataclass
class UlmSymbols:
    domain: str
    client_events: set[str] = field(default_factory=set)
    server_events: set[str] = field(default_factory=set)
    events: set[str] = field(default_factory=set)
    payloads: set[str] = field(default_factory=set)
    payload_fields: dict[str, set[str]] = field(default_factory=dict)
    services: set[str] = field(default_factory=set)
    entities: set[str] = field(default_factory=set)
    constants: dict[str, str] = field(default_factory=dict)
    enums: dict[str, set[str]] = field(default_factory=dict)


def extract_ulm_symbols(ulm: UlmFile) -> UlmSymbols:
    symbols = UlmSymbols(domain=ulm.domain)
    symbols.payloads = set(ulm.payloads)
    symbols.payload_fields = {k: set(v) for k, v in ulm.payload_fields.items()}
    symbols.services = set(ulm.services)
    symbols.entities = set(ulm.entities)
    symbols.constants = dict(ulm.constants)
    symbols.enums = {k: set(v) for k, v in ulm.enums.items()}
    for event in ulm.events:
        if event.kind == "ClientEvent":
            symbols.client_events.add(event.name)
        elif event.kind == "ServerEvent":
            symbols.server_events.add(event.name)
        else:
            symbols.events.add(event.name)
    return symbols
