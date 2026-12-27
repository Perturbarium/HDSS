from __future__ import annotations

import re

from hdss.diagnostics import Diagnostic, Severity
from hdss.parse.common import ParseError
from hdss.parse.ulm.parse import UlmFile, parse_ulm, strip_ulm_strings_and_comment

UIM_SLOT_RE = re.compile(r"(?<![&A-Za-z0-9_])&[A-Za-z_]\w*")
COMPOUND_LOGIC_RE = re.compile(r"(&&|\|\|)")
ENUM_REF_RE = re.compile(r"<(?P<kind>[A-Za-z_][A-Za-z0-9_]*):(?P<variant>[A-Za-z_][A-Za-z0-9_]*)>")


def lint_ulm(ulm: UlmFile) -> list[Diagnostic]:
    diagnostics: list[Diagnostic] = []
    if not ulm.domain:
        diagnostics.append(
            Diagnostic(
                code="ULM001",
                severity=Severity.ERROR,
                message="Missing root <Domain:...>",
                path=ulm.path,
                hint="Start every .ulm file with a root domain declaration, e.g.: <Domain:MySystem>",
            )
        )
    if not ulm.events:
        diagnostics.append(
            Diagnostic(
                code="ULM002",
                severity=Severity.WARNING,
                message="No events declared",
                path=ulm.path,
            )
        )

    found_frame_op = False
    found_slot_op = False
    found_compound_op = False
    for lineno, line in enumerate(ulm.source.splitlines(), start=1):
        cleaned = strip_ulm_strings_and_comment(line)
        if not cleaned.strip():
            continue
        if not found_frame_op and "::" in cleaned:
            found_frame_op = True
            diagnostics.append(
                Diagnostic(
                    code="ULM003",
                    severity=Severity.ERROR,
                    message="Forbidden UIO frame operator :: in ULM",
                    path=ulm.path,
                    line=lineno,
                    hint="Declare frame IDs (::...) in io/*.uio and reference them in ULM via [Payload:Name].",
                )
            )
        if not found_slot_op and UIM_SLOT_RE.search(cleaned):
            found_slot_op = True
            diagnostics.append(
                Diagnostic(
                    code="ULM003",
                    severity=Severity.ERROR,
                    message="Forbidden UIM slot operator & in ULM",
                    path=ulm.path,
                    line=lineno,
                    hint="Declare UI slot anchors (&...) in interface/*.uim, not logic/*.ulm.",
                )
            )
        if not found_compound_op and COMPOUND_LOGIC_RE.search(cleaned):
            found_compound_op = True
            diagnostics.append(
                Diagnostic(
                    code="ULM004",
                    severity=Severity.ERROR,
                    message="Compound logical operator (&& / ||) is not supported in ULM",
                    path=ulm.path,
                    line=lineno,
                    hint="Split compound guards onto separate '?' lines or nest branch blocks.",
                )
            )
        if ulm.enums:
            for match in ENUM_REF_RE.finditer(cleaned):
                kind = match.group("kind")
                variant = match.group("variant")
                if kind in ulm.enums and variant not in ulm.enums[kind]:
                    declared = ", ".join(sorted(ulm.enums[kind]))
                    diagnostics.append(
                        Diagnostic(
                            code="ULM005",
                            severity=Severity.ERROR,
                            message=(
                                f"Undeclared enum variant <{kind}:{variant}>; "
                                f"declared variants: {declared}"
                            ),
                            path=ulm.path,
                            line=lineno,
                            hint=f"Use a declared {kind} variant ({declared}) or add '{variant}' to 'enum {kind}'.",
                        )
                    )

    return diagnostics


def parse_ulm_file(text: str, path: str) -> tuple[UlmFile | None, list[Diagnostic]]:
    try:
        return parse_ulm(text, path=path), []
    except ParseError as exc:
        return None, [
            Diagnostic(
                code="ULM000",
                severity=Severity.ERROR,
                message=str(exc),
                path=path,
                line=exc.line,
                col=exc.col,
                hint=exc.hint,
            )
        ]
