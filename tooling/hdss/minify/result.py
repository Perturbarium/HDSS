from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class MinifyResult:
    minified: str
    symbols: dict[str, str] = field(default_factory=dict)
