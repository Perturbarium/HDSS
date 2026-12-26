from __future__ import annotations

from hdss.diagnostics import Diagnostic, Severity
from hdss.parse.common import ParseError
from hdss.parse.ulm.parse import UlmFile, parse_ulm


def lint_ulm(ulm: UlmFile) -> list[Diagnostic]:
    diagnostics: list[Diagnostic] = []
    if not ulm.domain:
        diagnostics.append(
            Diagnostic(
                code="ULM001",
                severity=Severity.ERROR,
                message="Missing root <Domain:...>",
                path=ulm.path,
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
    if "::" in ulm.source:
        diagnostics.append(
            Diagnostic(
                code="ULM003",
                severity=Severity.ERROR,
                message="Forbidden UIO frame operator :: in ULM",
                path=ulm.path,
            )
        )
    if "&" in ulm.source and "&" in ulm.source.split("::")[0]:
        for line in ulm.source.splitlines():
            if "&" in line and not line.strip().startswith("#"):
                diagnostics.append(
                    Diagnostic(
                        code="ULM003",
                        severity=Severity.ERROR,
                        message="Forbidden UIM slot operator & in ULM",
                        path=ulm.path,
                    )
                )
                break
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
            )
        ]
