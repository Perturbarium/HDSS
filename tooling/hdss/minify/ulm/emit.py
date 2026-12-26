from __future__ import annotations

import re

from hdss.minify.abbrev import abbrev_for, strip_comments_and_collapse
from hdss.minify.result import MinifyResult


def minify_ulm(source: str) -> MinifyResult:
    symbols: dict[str, str] = {}
    used: set[str] = set()
    name_cache: dict[str, str] = {}
    text = source

    def dom_token(name: str) -> str:
        return f"(DOM:{abbrev_for(name, used, name_cache)})"

    for match in re.finditer(r"<Domain:([A-Za-z_][A-Za-z0-9_]*)>", text):
        token = dom_token(match.group(1))
        symbols[token] = match.group(0)
    text = re.sub(
        r"<Domain:([A-Za-z_][A-Za-z0-9_]*)>",
        lambda m: dom_token(m.group(1)),
        text,
    )

    for kind, prefix in (
        ("ClientEvent", "CEV"),
        ("ServerEvent", "SEV"),
        ("Event", "LEV"),
    ):
        def event_token(name: str, p: str = prefix) -> str:
            return f"({p}:{abbrev_for(name, used, name_cache)})"

        for match in re.finditer(rf"\[{kind}:([A-Za-z_][A-Za-z0-9_]*)\]", text):
            token = event_token(match.group(1))
            symbols[token] = match.group(0)
        text = re.sub(
            rf"\[{kind}:([A-Za-z_][A-Za-z0-9_]*)",
            lambda m, p=prefix: event_token(m.group(1), p),
            text,
        )

    def service_token(name: str) -> str:
        return f"(SRV:{abbrev_for(name, used, name_cache)})"

    for match in re.finditer(r"<Service:([A-Za-z_][A-Za-z0-9_]*)>", text):
        token = service_token(match.group(1))
        symbols[token] = match.group(0)
    text = re.sub(
        r"!<Service:([A-Za-z_][A-Za-z0-9_]*)>",
        lambda m: f"!{service_token(m.group(1))}",
        text,
    )

    def payload_token(name: str) -> str:
        return f"[PL:{abbrev_for(name, used, name_cache)}"

    for match in re.finditer(r"\[Payload:([A-Za-z_][A-Za-z0-9_]*)", text):
        token = payload_token(match.group(1))
        symbols[token] = f"[Payload:{match.group(1)}"
    text = re.sub(
        r"\[Payload:([A-Za-z_][A-Za-z0-9_]*)",
        lambda m: payload_token(m.group(1)),
        text,
    )

    collapsed = strip_comments_and_collapse(text)
    collapsed = collapsed.replace("} => {", "}=>{").replace("} ~ {", "}~{")
    collapsed = re.sub(r"\s+", "", collapsed)
    parts = re.split(r"(?<=\})(?=\[|\()", collapsed)
    parts = [p for p in parts if p]
    if len(parts) > 1:
        collapsed = "|".join(parts)
    return MinifyResult(minified=collapsed, symbols=symbols)
