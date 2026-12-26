from __future__ import annotations

import re
from dataclasses import dataclass, field

from hdss.parse.uim.parse import UimFile, UimRegion, UimSlot, parse_uim

__all__ = [
    "UimSymbols",
    "extract_uim_symbols",
    "parse_uim",
    "UimFile",
    "UimRegion",
    "UimSlot",
]


@dataclass
class UimSymbols:
    surface: str
    regions: set[str] = field(default_factory=set)
    slots: set[str] = field(default_factory=set)
    tokens: set[str] = field(default_factory=set)
    events: set[str] = field(default_factory=set)
    domains: set[str] = field(default_factory=set)
    entities: set[str] = field(default_factory=set)
    affordances: list[dict] = field(default_factory=list)
    guards: list[str] = field(default_factory=list)


def _walk_region(region: UimRegion, symbols: UimSymbols) -> None:
    symbols.regions.add(region.name)
    for child in region.children:
        if isinstance(child, UimRegion):
            _walk_region(child, symbols)
        elif isinstance(child, UimSlot):
            symbols.slots.add(child.name)
            if child.guard:
                symbols.guards.append(child.guard)
                for match in re.finditer(r"<([^:>]+):([^>]+)>", child.guard):
                    kind, name = match.group(1), match.group(2)
                    if kind == "AuthStatus" or kind.endswith("Status"):
                        symbols.entities.add(name)
            if child.affordance:
                symbols.affordances.append(child.affordance)
                for prop in child.affordance.get("props", []):
                    val = prop.get("value")
                    if isinstance(val, str):
                        if val.startswith("[") and ":" in val:
                            symbols.events.add(val)
                        for match in re.finditer(r"<Domain:([^>]+)>", val):
                            symbols.domains.add(match.group(1))
            if child.presentation:
                for arg in child.presentation.get("args", []):
                    val = arg.get("value")
                    if isinstance(val, str) and val.startswith("$"):
                        symbols.tokens.add(val[1:])


def extract_uim_symbols(uim: UimFile) -> UimSymbols:
    symbols = UimSymbols(surface=uim.surface.name)
    for directive in uim.surface.directives:
        for arg in directive.get("args", []):
            val = arg.get("value")
            if isinstance(val, str) and val.startswith("$"):
                symbols.tokens.add(val[1:])
    for region in uim.surface.regions:
        _walk_region(region, symbols)
    return symbols
