from __future__ import annotations

from hdss.minify.map_text import MapSymbolEntry


def apply_symbols_to_text(text: str, symbols: list[MapSymbolEntry]) -> str:
    """Replace verbose HDSS tokens with minified abbreviations from the map."""
    for entry in sorted(symbols, key=lambda item: len(item.original), reverse=True):
        if entry.original in text:
            text = text.replace(entry.original, entry.token)
    return text
