from __future__ import annotations

import re


def abbrev_for(name: str, used: set[str], cache: dict[str, str]) -> str:
    if name not in cache:
        cache[name] = abbreviate(name, used)
    return cache[name]


def abbreviate(name: str, used: set[str]) -> str:
    if not name:
        return "X"
    parts = re.findall(r"[A-Z]?[a-z]+|[A-Z]+(?![a-z])|\d+", name)
    if not parts:
        parts = [name]
    letters = "".join(p[0].upper() for p in parts if p)
    if len(letters) < 2:
        letters = name[:3].upper()
    candidate = letters[:4]
    base = candidate
    suffix = 2
    while candidate in used:
        candidate = f"{base}{suffix}"
        suffix += 1
    used.add(candidate)
    return candidate


def strip_comments_and_collapse(source: str) -> str:
    lines: list[str] = []
    for line in source.splitlines():
        if line.strip().startswith("#"):
            continue
        stripped = line.strip()
        if stripped:
            lines.append(stripped)
    return "".join(lines)
