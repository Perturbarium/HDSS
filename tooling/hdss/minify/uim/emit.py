from __future__ import annotations

import re

from hdss.minify.abbrev import abbrev_for, strip_comments_and_collapse
from hdss.minify.result import MinifyResult


def minify_uim(source: str) -> MinifyResult:
    symbols: dict[str, str] = {}
    used: set[str] = set()
    name_cache: dict[str, str] = {}
    text = source

    def surface_token(name: str) -> str:
        return f"(SRF:{abbrev_for(name, used, name_cache)})"

    for match in re.finditer(r"<Surface:([A-Za-z_][A-Za-z0-9_]*)>", text):
        token = surface_token(match.group(1))
        symbols[token] = match.group(0)
    text = re.sub(
        r"<Surface:([A-Za-z_][A-Za-z0-9_]*)>",
        lambda m: surface_token(m.group(1)),
        text,
    )

    def region_token(name: str) -> str:
        return f"(RG:{abbrev_for(name, used, name_cache)})"

    for match in re.finditer(r"\[Region:([A-Za-z_][A-Za-z0-9_]*)]", text):
        token = region_token(match.group(1))
        symbols[token] = match.group(0)
    text = re.sub(
        r"\[Region:([A-Za-z_][A-Za-z0-9_]*)]",
        lambda m: region_token(m.group(1)),
        text,
    )

    replacements = [
        (r"Stack\(V,\s*center,\s*stretch\)", "Stk(V,ctr,str)"),
        (r"Stack\(V,\s*stretch\)", "Stk(V,str)"),
        (r"Cluster\(center\)", "Clst(ctr)"),
        (r"!Field\(", "!Fld("),
        (r"!PrimaryAction\(", "!Pri("),
        (r"!Link\(", "!Lnk("),
        (r"%Icon\(", "%Icn("),
        (r"%Text\(", "%Txt("),
        (r"%Alert\(", "%Alrt("),
        (r"@density\(comfortable\)", "@dn(cmf)"),
        (r"@density\(compact\)", "@dn(cpt)"),
        (r"@breakpoint\(narrow\)", "@bp(narrow)"),
    ]
    for pattern, repl in replacements:
        text = re.sub(pattern, repl, text)

    collapsed = strip_comments_and_collapse(text)
    collapsed = re.sub(r"\s+", "", collapsed)
    return MinifyResult(minified=collapsed, symbols=symbols)
