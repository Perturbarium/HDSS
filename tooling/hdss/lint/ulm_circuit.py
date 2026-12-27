from __future__ import annotations

from hdss.analysis.ulm_circuit.domain import analyze_domain_programs
from hdss.diagnostics import Diagnostic, Severity
from hdss.manifest.package import Package
from hdss.parse.common import ParseError
from hdss.parse.ulm.ast import parse_ulm_ast


def lint_ulm_circuit(package: Package, *, strict: bool = False) -> list[Diagnostic]:
    diagnostics: list[Diagnostic] = []
    programs = []

    for member in package.ulm_files:
        try:
            programs.append(parse_ulm_ast(member.text, path=member.rel_path))
        except ParseError as exc:
            diagnostics.append(
                Diagnostic(
                    code="ULM000",
                    severity=Severity.ERROR,
                    message=str(exc.message),
                    path=member.rel_path,
                    line=exc.line,
                    col=exc.col,
                    hint=exc.hint,
                )
            )

    if programs:
        diagnostics.extend(analyze_domain_programs(programs, strict=strict))

    return diagnostics
