from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class SourceSpan:
    line: int
    col: int
    end_line: int | None = None
    end_col: int | None = None


@dataclass
class ParseError(Exception):
    message: str
    path: str | None = None
    line: int | None = None
    col: int | None = None
    hint: str | None = None

    def __str__(self) -> str:
        loc = ""
        if self.path:
            loc = self.path
            if self.line is not None:
                loc += f":{self.line}"
        if loc:
            return f"{loc}: {self.message}"
        return self.message
