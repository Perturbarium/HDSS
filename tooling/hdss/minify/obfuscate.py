from __future__ import annotations

import re

from hdss.bundle.manifest_text import parse_manifest
from hdss.bundle.record import normalize_body
from hdss.minify.map_text import HdssMap, MapSymbolEntry

MARKUP_SUBSETS = frozenset({"ulm", "uio", "uim"})

_BODY_TOKEN_PATTERNS = (
    re.compile(r"\([A-Z]{2,4}:[A-Za-z0-9]+\)"),
    re.compile(r"\[PL:[A-Za-z0-9]+"),
    re.compile(r"\$[A-Za-z_][A-Za-z0-9_]*"),
    re.compile(r"<[^>]+>"),
    re.compile(r"![^({\s][^(\s]*"),
    re.compile(r"@Chn\([^)]+\)"),
    re.compile(r"@Chr\([^)]+\)"),
    re.compile(r"@Trn\([^)]+\)"),
    re.compile(r"@gRPC\(\d+\)"),
    re.compile(r"(?:logic|io|interface)/[A-Za-z0-9_./-]+"),
    re.compile(r"(?:presentation|environment)\.[a-z.]+"),
    re.compile(r"urn:[^\s]+"),
)

_LITERAL_PATTERN = re.compile(
    r"<[^>]+>|"
    r"(?:logic|io|interface)/[A-Za-z0-9_./-]+|"
    r"(?:presentation|environment)\.[a-z.]+|"
    r"urn:[^\s]+|"
    r"\$[A-Za-z_][A-Za-z0-9_]*|"
    r"\.[A-Za-z_][A-Za-z0-9_]*|"
    r"[A-Za-z_][A-Za-z0-9_]*"
)

_SKIP_LITERALS = frozenset({"sha256", "true", "false", "null", "exit"})

OPAQUE_BASE = 0xE000
OPAQUE_LIMIT = 0xF8FF


def is_opaque_char(ch: str) -> bool:
    if not ch:
        return False
    code = ord(ch)
    return OPAQUE_BASE <= code <= OPAQUE_LIMIT


class ObfuscationTable:
    def __init__(self) -> None:
        self._next = 0
        self._by_plain: dict[str, str] = {}

    def assign(self, plain: str) -> str:
        if plain in self._by_plain:
            return self._by_plain[plain]
        if self._next > (OPAQUE_LIMIT - OPAQUE_BASE):
            raise ValueError("Opaque id space exhausted")
        opaque = chr(OPAQUE_BASE + self._next)
        self._next += 1
        self._by_plain[plain] = opaque
        return opaque

    def replacements(self) -> list[tuple[str, str]]:
        return sorted(self._by_plain.items(), key=lambda item: len(item[0]), reverse=True)

    def apply(self, text: str) -> str:
        for plain, opaque in self.replacements():
            text = text.replace(plain, opaque)
        return text


def _should_skip_literal(value: str) -> bool:
    if not value:
        return True
    if len(value) == 1:
        return True
    if all(is_opaque_char(ch) for ch in value):
        return True
    if value in _SKIP_LITERALS:
        return True
    if re.fullmatch(r"0x[0-9a-fA-F]+", value):
        return True
    if re.fullmatch(r"[0-9]+", value):
        return True
    if re.fullmatch(r"[0-9a-f]{64}", value):
        return True
    if re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9:TZ]+", value):
        return True
    return False


def _assign_plaintext(table: ObfuscationTable, value: str) -> None:
    if not value or _should_skip_literal(value):
        return
    table.assign(value)


def _collect_literals(text: str) -> set[str]:
    return {match.group(0) for match in _LITERAL_PATTERN.finditer(text)}


def _collect_body_tokens(container) -> set[str]:
    found: set[str] = set()
    for record in container.records:
        if not record.body:
            continue
        text = normalize_body(record.body)
        for pattern in _BODY_TOKEN_PATTERNS:
            found.update(pattern.findall(text))
        found.update(_collect_literals(text))
    return found


def _resolve_markup_token(sym_token: str, body_tokens: set[str]) -> str | None:
    if sym_token in body_tokens:
        return sym_token
    if sym_token.endswith(")"):
        prefix = sym_token[:-1]
        matches = [token for token in body_tokens if token.startswith(prefix) and token.endswith(")")]
        if len(matches) == 1:
            return matches[0]
    return None


def _register_manifest_vocabulary(table: ObfuscationTable, manifest_body: str) -> None:
    manifest = parse_manifest(manifest_body)
    for value in manifest.members:
        _assign_plaintext(table, value)
    for value in manifest.domains:
        _assign_plaintext(table, value)
    for value in manifest.surfaces:
        _assign_plaintext(table, value)
    for value in manifest.io_namespaces:
        _assign_plaintext(table, value)
    for value in manifest.services:
        _assign_plaintext(table, value)
    for value in manifest.entities:
        _assign_plaintext(table, value)
    if manifest.package_id:
        _assign_plaintext(table, manifest.package_id)
    for anchor in manifest.anchors:
        _assign_plaintext(table, anchor.id)
        if anchor.ulm:
            _assign_plaintext(table, anchor.ulm)
        if anchor.uio_frame:
            _assign_plaintext(table, anchor.uio_frame)
        if anchor.uio_schema:
            _assign_plaintext(table, anchor.uio_schema)
        if anchor.uio_junction:
            _assign_plaintext(table, anchor.uio_junction)
        for slot in anchor.uim_slots:
            _assign_plaintext(table, slot)
    for slot in manifest.environment_slots:
        ontology = slot.get("ontology", "")
        if ontology:
            _assign_plaintext(table, ontology)
        provider = slot.get("provider_kind")
        if provider:
            _assign_plaintext(table, provider)


def _sync_opaque_paths(container, table: ObfuscationTable) -> None:
    from hdss.bundle.manifest_text import _subset_code, emit_manifest_compact, parse_manifest

    manifest_rec = container.manifest_record()
    if manifest_rec is None:
        return
    manifest = parse_manifest(normalize_body(manifest_rec.body))
    path_map: dict[str, str] = {}
    for record in container.member_records():
        opaque = table.assign(record.path)
        path_map[record.path] = opaque
        record.path = opaque
    manifest.members = [path_map.get(path, path) for path in manifest.members]
    manifest.member_digests = {
        path_map.get(path, path): digest for path, digest in manifest.member_digests.items()
    }
    manifest.member_subsets = [
        _subset_code(record.subset or "", record.kind) for record in container.member_records()
    ]
    member_specs = [
        (record.path, record.subset or "", record.kind) for record in container.member_records()
    ]
    manifest_rec.body = emit_manifest_compact(manifest, member_specs)


def _finalize_replacement_table(
    table: ObfuscationTable,
    verbose_by_abbrev: dict[str, str],
) -> list[MapSymbolEntry]:
    entries: list[MapSymbolEntry] = []
    for plain, opaque in table._by_plain.items():
        original = verbose_by_abbrev.get(plain, plain)
        entries.append(MapSymbolEntry(path="", subset="", token=opaque, original=original))
    return entries


def apply_obfuscation(container, hdss_map: HdssMap) -> None:
    table = ObfuscationTable()
    markup_symbols = [sym for sym in hdss_map.symbols if sym.subset in MARKUP_SUBSETS]
    verbose_by_abbrev = {sym.token: sym.original for sym in markup_symbols}

    body_tokens = _collect_body_tokens(container)
    for token in sorted(body_tokens, key=len, reverse=True):
        if not _should_skip_literal(token):
            table.assign(token)

    manifest_rec = container.manifest_record()
    if manifest_rec is not None and manifest_rec.body:
        _register_manifest_vocabulary(table, normalize_body(manifest_rec.body))

    for record in container.member_records():
        if not record.body:
            continue
        text = normalize_body(record.body)
        for literal in sorted(_collect_literals(text), key=len, reverse=True):
            if literal in table._by_plain:
                continue
            if any(literal in longer for longer in table._by_plain if len(longer) > len(literal)):
                continue
            _assign_plaintext(table, literal)

    for sym in markup_symbols:
        resolved = _resolve_markup_token(sym.token, body_tokens)
        abbrev = resolved if resolved is not None else sym.token
        if abbrev in table._by_plain:
            sym.token = table._by_plain[abbrev]

    _sync_opaque_paths(container, table)

    for record in container.records:
        if record.body:
            record.body = table.apply(normalize_body(record.body))

    hdss_map.symbols = _finalize_replacement_table(table, verbose_by_abbrev)
