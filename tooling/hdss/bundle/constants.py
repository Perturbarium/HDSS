from __future__ import annotations

# Source wire — authoring, pack, post-unminify
RECORD_START = "<<<HDSS/RECORD>>>"
BODY_START = "<<<HDSS/BODY>>>"
RECORD_END = "<<<HDSS/END>>>"

MAP_START = "<<<HDSS/MAP>>>"
MAP_END = "<<<HDSS/MAP/END>>>"
MAP_SUBSET = "<<<HDSS/MAP/SUBSET>>>"
MAP_MEMBER = "<<<HDSS/MAP/MEMBER>>>"
MAP_SOURCE = "<<<HDSS/MAP/SOURCE>>>"
MAP_SYMBOL = "<<<HDSS/MAP/SYMBOL>>>"
MAP_RECORD = "<<<HDSS/MAP/RECORD>>>"
SOURCE_BODY_START = BODY_START
SOURCE_BODY_END = RECORD_END

# Minified wire — compact delimiters after hdss minify
MIN_RECORD_START = "<<R>>"
MIN_BODY_START = "<<B>>"
MIN_RECORD_END = "<<E>>"

MIN_MAP_START = "<<M>>"
MIN_MAP_END = "<<M/E>>"
MIN_MAP_RECORD = "<<MR>>"
MIN_MAP_SOURCE = "<<MS>>"
MIN_MAP_SYMBOL = "<<MY>>"

MIN_DICT_START = "<<D>>"
MIN_DICT_END = "<<D/E>>"

FORBIDDEN_BODY_LINES = frozenset(
    {
        RECORD_START,
        BODY_START,
        RECORD_END,
        MAP_START,
        MAP_END,
        MAP_SUBSET,
        MAP_MEMBER,
        MAP_SOURCE,
        MAP_SYMBOL,
        MAP_RECORD,
        MIN_RECORD_START,
        MIN_BODY_START,
        MIN_RECORD_END,
        MIN_MAP_START,
        MIN_MAP_END,
        MIN_MAP_RECORD,
        MIN_MAP_SOURCE,
        MIN_MAP_SYMBOL,
        MIN_DICT_START,
        MIN_DICT_END,
    }
)

GRAMMAR_MAP = {
    "ulm": "ulm/1",
    "uio": "uio/1",
    "uim": "uim/1",
    "manifest": "manifest/1",
}
