from __future__ import annotations

import re

from hdss.diagnostics import Diagnostic, Severity
from hdss.parse.common import ParseError
from hdss.parse.uim.parse import UimFile, UimRegion, UimSlot, parse_uim

BREAKPOINT_BLOCK_RE = re.compile(r"@breakpoint\([^)]+\)\s*~\s*\{", re.MULTILINE)
REGION_IN_BREAKPOINT_RE = re.compile(r"\[Region:")
SLOT_IN_BREAKPOINT_RE = re.compile(r"&[A-Za-z_][A-Za-z0-9_]*")


def lint_uim(uim: UimFile) -> list[Diagnostic]:
    diagnostics: list[Diagnostic] = []
    if not uim.surface.name:
        diagnostics.append(
            Diagnostic(
                code="UIM001",
                severity=Severity.ERROR,
                message="Missing root <Surface:...>",
                path=uim.path,
            )
        )

    slots: set[str] = set()
    regions: set[str] = set()

    def walk(region: UimRegion) -> None:
        if region.name in regions:
            diagnostics.append(
                Diagnostic(
                    code="UIM002",
                    severity=Severity.ERROR,
                    message=f"Duplicate region name: {region.name}",
                    path=uim.path,
                )
            )
        regions.add(region.name)
        if not region.primitive:
            diagnostics.append(
                Diagnostic(
                    code="UIM003",
                    severity=Severity.ERROR,
                    message=f"Region {region.name} missing layout primitive",
                    path=uim.path,
                )
            )
        for child in region.children:
            if isinstance(child, UimRegion):
                walk(child)
            elif isinstance(child, UimSlot):
                if child.name in slots:
                    diagnostics.append(
                        Diagnostic(
                            code="UIM004",
                            severity=Severity.ERROR,
                            message=f"Duplicate slot ID: &{child.name}",
                            path=uim.path,
                        )
                    )
                slots.add(child.name)
                if child.affordance:
                    props = {p["name"]: p["value"] for p in child.affordance.get("props", [])}
                    if child.affordance.get("role") == "Field" and "bind" not in props:
                        if "PrimaryAction" not in child.affordance.get("role", ""):
                            pass
                    if child.affordance.get("role") == "PrimaryAction" and "on" not in props:
                        diagnostics.append(
                            Diagnostic(
                                code="UIM005",
                                severity=Severity.ERROR,
                                message=f"PrimaryAction &{child.name} missing on: event binding",
                                path=uim.path,
                            )
                        )

    for region in uim.surface.regions:
        walk(region)

    diagnostics.extend(_lint_breakpoint_deltas(uim))

    return diagnostics


def _lint_breakpoint_deltas(uim: UimFile) -> list[Diagnostic]:
    diagnostics: list[Diagnostic] = []
    if not uim.source:
        return diagnostics

    for match in BREAKPOINT_BLOCK_RE.finditer(uim.source):
        start = match.end()
        depth = 1
        pos = start
        while pos < len(uim.source) and depth > 0:
            if uim.source[pos] == "{":
                depth += 1
            elif uim.source[pos] == "}":
                depth -= 1
            pos += 1
        body = uim.source[start : pos - 1]
        if REGION_IN_BREAKPOINT_RE.search(body):
            diagnostics.append(
                Diagnostic(
                    code="UIM006",
                    severity=Severity.ERROR,
                    message="Breakpoint patch must not redeclare regions (delta-only)",
                    path=uim.path,
                )
            )
        if SLOT_IN_BREAKPOINT_RE.search(body):
            diagnostics.append(
                Diagnostic(
                    code="UIM006",
                    severity=Severity.ERROR,
                    message="Breakpoint patch must not declare new slot trees (delta-only)",
                    path=uim.path,
                )
            )
    return diagnostics


def parse_uim_file(text: str, path: str) -> tuple[UimFile | None, list[Diagnostic]]:
    try:
        return parse_uim(text, path=path), []
    except ParseError as exc:
        return None, [
            Diagnostic(
                code="UIM000",
                severity=Severity.ERROR,
                message=str(exc),
                path=path,
                line=exc.line,
                col=exc.col,
            )
        ]
