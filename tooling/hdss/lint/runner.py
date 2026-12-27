from __future__ import annotations

from pathlib import Path

import yaml

import re

from hdss.diagnostics import Diagnostic, Severity
from hdss.lint.cross import lint_cross
from hdss.lint.uim import lint_uim, parse_uim_file
from hdss.lint.uio import lint_uio, parse_uio_file
from hdss.lint.ulm import lint_ulm, parse_ulm_file
from hdss.manifest.discover import discover_package
from hdss.manifest.package import Package
from hdss.manifest.yaml_manifest import lint_presentation
from hdss.parse.uim.symbols import extract_uim_symbols
from hdss.parse.uio.symbols import extract_uio_symbols
from hdss.parse.ulm.symbols import extract_ulm_symbols
from hdss.symbols.merge import merge_uim_symbols, merge_uio_symbols, merge_ulm_symbols, package_domains
from hdss.symbols.registry import PackageIndex


def build_package_index(package: Package, *, parse: bool = True) -> PackageIndex:
    index = PackageIndex()
    if not parse:
        return index

    merged_ulm = merge_ulm_symbols(package)
    if merged_ulm:
        index.ulm = merged_ulm
        index.domains = package_domains(package)

    merged_uio = merge_uio_symbols(package)
    if merged_uio:
        index.uio = merged_uio

    merged_uim = merge_uim_symbols(package)
    if merged_uim:
        index.uim = merged_uim

    if package.environment_schema:
        data = yaml.safe_load(package.environment_schema.text) or {}
        for binding in data.get("infrastructure_bindings", []):
            ontology = binding.get("ontology", "")
            match = re.search(r"<Service:([^>]+)>", ontology)
            if match:
                index.services.add(match.group(1))

    return index


def lint_package(path, *, check_anchors: bool = True, strict: bool = False) -> list[Diagnostic]:
    root = Path(path)
    diagnostics: list[Diagnostic] = []

    package, discover_diags = discover_package(root)
    diagnostics.extend(discover_diags)
    if package is None:
        return diagnostics

    parsed_ulm = None
    parsed_uio = None
    parsed_uim = None
    uim_tokens: set[str] = set()

    for member in package.ulm_files:
        ulm, diags = parse_ulm_file(member.text, member.rel_path)
        diagnostics.extend(diags)
        if ulm:
            parsed_ulm = ulm
            diagnostics.extend(lint_ulm(ulm))

    from hdss.lint.ulm_circuit import lint_ulm_circuit

    diagnostics.extend(lint_ulm_circuit(package, strict=strict))

    for member in package.uio_files:
        uio, diags = parse_uio_file(member.text, member.rel_path)
        diagnostics.extend(diags)
        if uio:
            parsed_uio = uio
            diagnostics.extend(lint_uio(uio, strict=strict))

    for member in package.uim_files:
        uim, diags = parse_uim_file(member.text, member.rel_path)
        diagnostics.extend(diags)
        if uim:
            parsed_uim = uim
            diagnostics.extend(lint_uim(uim))
            uim_tokens |= extract_uim_symbols(uim).tokens

    if package.presentation:
        diagnostics.extend(lint_presentation(package.presentation, uim_tokens))

    if parsed_ulm and parsed_uio and parsed_uim:
        pkg_index = build_package_index(package)
        diagnostics.extend(lint_cross(pkg_index))

    if check_anchors:
        from hdss.bundle.aio_container import load_aio
        from hdss.symbols.anchors import anchors_from_dicts, build_anchors, verify_anchors

        aio_candidates = sorted(
            p for p in root.glob("*.aio") if not p.name.endswith(".min.aio")
        )
        if len(aio_candidates) == 1:
            manifest = load_aio(aio_candidates[0]).manifest()
            diagnostics.extend(verify_anchors(package, manifest.anchors))
        else:
            pkg_index = build_package_index(package)
            diagnostics.extend(
                verify_anchors(package, anchors_from_dicts(build_anchors(pkg_index)))
            )

    return diagnostics
