from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any


class Severity(str, Enum):
    ERROR = "error"
    WARNING = "warning"


@dataclass(frozen=True)
class Diagnostic:
    code: str
    severity: Severity
    message: str
    path: str | None = None
    line: int | None = None
    col: int | None = None
    hint: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "severity": self.severity.value,
            "message": self.message,
            "path": self.path,
            "line": self.line,
            "col": self.col,
            "hint": self.hint,
        }


def _location(diag: Diagnostic) -> str:
    if not diag.path:
        return ""
    loc = diag.path
    if diag.line is not None:
        loc += f":{diag.line}"
        if diag.col is not None:
            loc += f":{diag.col}"
    return loc


def render_diagnostics(diagnostics: list[Diagnostic], fmt: str = "text") -> str:
    if fmt == "json":
        import json

        return json.dumps([d.to_dict() for d in diagnostics], indent=2)

    if not diagnostics:
        return ""

    from rich.console import Console
    from rich.table import Table
    from io import StringIO

    buffer = StringIO()
    console = Console(file=buffer, force_terminal=True, width=120)
    table = Table(show_header=True, header_style="bold")
    table.add_column("Location", style="cyan", no_wrap=True)
    table.add_column("Sev", style="bold")
    table.add_column("Code")
    table.add_column("Message")
    for diag in diagnostics:
        sev_style = "red" if diag.severity == Severity.ERROR else "yellow"
        table.add_row(
            _location(diag) or "-",
            f"[{sev_style}]{diag.severity.value}[/{sev_style}]",
            diag.code,
            diag.message if not diag.hint else f"{diag.message}\n  hint: {diag.hint}",
        )
    console.print(table)
    return buffer.getvalue().rstrip()


def exit_code(diagnostics: list[Diagnostic]) -> int:
    if any(d.severity == Severity.ERROR for d in diagnostics):
        return 1
    return 0
