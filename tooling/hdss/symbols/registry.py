from __future__ import annotations

from dataclasses import dataclass, field

from hdss.parse.ulm.symbols import UlmSymbols
from hdss.parse.uio.symbols import UioSymbols
from hdss.parse.uim.symbols import UimSymbols


@dataclass
class PackageIndex:
    ulm: UlmSymbols | None = None
    uio: UioSymbols | None = None
    uim: UimSymbols | None = None
    domains: set[str] = field(default_factory=set)
    services: set[str] = field(default_factory=set)

    def client_event_ref(self, name: str) -> str:
        return f"[ClientEvent:{name}]"

    def server_event_ref(self, name: str) -> str:
        return f"[ServerEvent:{name}]"

    def event_ref(self, name: str) -> str:
        return f"[Event:{name}]"

    def payload_ref(self, name: str) -> str:
        return f"[Payload:{name}]"

    def entity_ref(self, kind: str, name: str) -> str:
        return f"<{kind}:{name}>"
