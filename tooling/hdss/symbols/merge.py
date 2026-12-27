from __future__ import annotations

from hdss.lint.uim import parse_uim_file
from hdss.lint.ulm import parse_ulm_file
from hdss.lint.uio import parse_uio_file
from hdss.manifest.package import Package
from hdss.parse.uim.symbols import UimSymbols, extract_uim_symbols
from hdss.parse.uio.symbols import UioSymbols, extract_uio_symbols
from hdss.parse.ulm.symbols import UlmSymbols, extract_ulm_symbols


def merge_ulm_symbols(package: Package) -> UlmSymbols | None:
    merged: UlmSymbols | None = None
    for member in package.ulm_files:
        ulm, _ = parse_ulm_file(member.text, member.rel_path)
        if not ulm:
            continue
        sym = extract_ulm_symbols(ulm)
        if merged is None:
            merged = UlmSymbols(domain=sym.domain)
        merged.client_events |= sym.client_events
        merged.server_events |= sym.server_events
        merged.events |= sym.events
        merged.payloads |= sym.payloads
        for name, fields in sym.payload_fields.items():
            merged.payload_fields.setdefault(name, set()).update(fields)
        merged.services |= sym.services
        merged.entities |= sym.entities
        merged.constants.update(sym.constants)
        for enum_name, variants in sym.enums.items():
            merged.enums.setdefault(enum_name, set()).update(variants)
        if "Runtime" in sym.domain or merged.domain == "":
            merged.domain = sym.domain
    return merged


def merge_uio_symbols(package: Package) -> UioSymbols | None:
    merged: UioSymbols | None = None
    for member in package.uio_files:
        uio, _ = parse_uio_file(member.text, member.rel_path)
        if not uio:
            continue
        sym = extract_uio_symbols(uio)
        if merged is None:
            merged = UioSymbols(io_namespace=sym.io_namespace)
        merged.frames.update(sym.frames)
        merged.schemas.update(sym.schemas)
        merged.ingress_routes.extend(sym.ingress_routes)
        merged.egress_routes.extend(sym.egress_routes)
    return merged


def merge_uim_symbols(package: Package) -> UimSymbols | None:
    merged: UimSymbols | None = None
    for member in package.uim_files:
        uim, _ = parse_uim_file(member.text, member.rel_path)
        if not uim:
            continue
        sym = extract_uim_symbols(uim)
        if merged is None:
            merged = UimSymbols(surface=sym.surface)
        merged.regions |= sym.regions
        merged.slots |= sym.slots
        merged.tokens |= sym.tokens
        merged.events |= sym.events
        merged.domains |= sym.domains
        merged.entities |= sym.entities
        merged.affordances.extend(sym.affordances)
        merged.guards.extend(sym.guards)
    return merged


def package_domains(package: Package) -> set[str]:
    domains: set[str] = set()
    for member in package.ulm_files:
        ulm, _ = parse_ulm_file(member.text, member.rel_path)
        if ulm and ulm.domain:
            domains.add(ulm.domain)
    return domains
