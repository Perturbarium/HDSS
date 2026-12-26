from __future__ import annotations

import re

from hdss.minify.abbrev import abbrev_for, strip_comments_and_collapse
from hdss.minify.result import MinifyResult


def minify_uio(source: str) -> MinifyResult:
    symbols: dict[str, str] = {}
    used: set[str] = set()
    name_cache: dict[str, str] = {}
    text = source

    def io_token(name: str) -> str:
        return f"(IO:{abbrev_for(name, used, name_cache)})"

    for match in re.finditer(r"<IO:([A-Za-z_][A-Za-z0-9_]*)>", text):
        token = io_token(match.group(1))
        symbols[token] = match.group(0)
    text = re.sub(
        r"<IO:([A-Za-z_][A-Za-z0-9_]*)>",
        lambda m: io_token(m.group(1)),
        text,
    )

    text = re.sub(r"@Channel\(type:\s*network\)", "@Chn(net)", text)
    text = re.sub(
        r"@Charset\(encoding:\s*UTF-8,\s*normalization:\s*NFC\)",
        "@Chr(UTF-8,NFC)",
        text,
    )
    text = re.sub(r"@gRPC\(port:\s*(\d+)[^)]*\)", r"@gRPC(\1)", text)
    text = re.sub(r"@Transport\(encoding:\s*\$Protobuf,\s*security:\s*TLS\)", "@Trn($PB,TLS)", text)

    def dollar_token(name: str) -> str:
        return f"${abbrev_for(name, used, name_cache)}"

    for match in re.finditer(r"\$([A-Za-z_][A-Za-z0-9_]*)", text):
        symbols[dollar_token(match.group(1))] = f"${match.group(1)}"
    text = re.sub(
        r"\$([A-Za-z_][A-Za-z0-9_]*)",
        lambda m: dollar_token(m.group(1)),
        text,
    )

    text = re.sub(r"\[Ingress:\s*Stream\]", "[Ing:Str]", text)
    text = re.sub(r"\[Egress:\s*Stream\]", "[Egr:Str]", text)
    text = re.sub(r"string", "str", text)
    text = re.sub(r"int32", "i32", text)

    collapsed = strip_comments_and_collapse(text)
    collapsed = re.sub(r"\s+", "", collapsed)
    return MinifyResult(minified=collapsed, symbols=symbols)
