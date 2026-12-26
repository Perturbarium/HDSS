from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class LayoutNode:
    kind: str
    props: dict[str, Any] = field(default_factory=dict)
    children: list[Any] = field(default_factory=list)
    text: str | None = None
    slot: str | None = None
    visible: bool = True
    guard_value: str | None = None
    guard_field: str | None = None
