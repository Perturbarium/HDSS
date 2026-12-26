from __future__ import annotations

from dataclasses import dataclass, field

from hdss.parse.uio.parse import UioFile, UioFrame, UioJunction, parse_uio

__all__ = ["UioSymbols", "extract_uio_symbols", "parse_uio"]


@dataclass
class UioSymbols:
    io_namespace: str
    frames: dict[str, str] = field(default_factory=dict)
    schemas: dict[str, list[dict[str, str]]] = field(default_factory=dict)
    ingress_routes: list[tuple[str, str]] = field(default_factory=list)
    egress_routes: list[tuple[str, str]] = field(default_factory=list)


def extract_uio_symbols(uio: UioFile) -> UioSymbols:
    symbols = UioSymbols(io_namespace=uio.io_namespace)
    for frame in uio.frames:
        symbols.frames[frame.frame_id] = frame.schema_name
        schema_key = frame.schema_name.lstrip("$")
        variants = frame.field_variants()
        symbols.schemas[schema_key] = variants[-1] if variants else frame.fields
    for junction in uio.junctions:
        for route in junction.routes:
            if route.kind == "ingress" and route.frame_id and route.event:
                symbols.ingress_routes.append((route.frame_id, route.event))
            elif route.kind == "egress" and route.frame_id and route.event:
                symbols.egress_routes.append((route.event, route.frame_id))
    return symbols
