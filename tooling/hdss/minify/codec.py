from __future__ import annotations

from hdss.bundle.record import normalize_body
from hdss.minify.abbrev import strip_comments_and_collapse
from hdss.minify.result import MinifyResult
from hdss.minify.uim.emit import minify_uim
from hdss.minify.uio.emit import minify_uio
from hdss.minify.ulm.emit import minify_ulm


def canonical_unminified_body(source: str, subset: str) -> str:
    result = minify_markup(normalize_body(source), subset)
    text = result.minified
    for token, original in sorted(result.symbols.items(), key=lambda item: len(item[0]), reverse=True):
        text = text.replace(token, original)
    return text


def minify_markup(source: str, subset: str) -> MinifyResult:
    if subset == "ulm":
        return minify_ulm(source)
    if subset == "uio":
        return minify_uio(source)
    if subset == "uim":
        return minify_uim(source)
    return MinifyResult(minified=strip_comments_and_collapse(source))
