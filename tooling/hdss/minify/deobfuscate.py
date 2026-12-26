from __future__ import annotations

from hdss.bundle.manifest_text import emit_manifest, parse_manifest
from hdss.bundle.record import normalize_body
from hdss.minify.map_text import HdssMap, resolve_record_path


def deobfuscate_text(text: str, hdss_map: HdssMap) -> str:
    replacements = sorted(
        {(sym.token, sym.original) for sym in hdss_map.symbols if sym.token},
        key=lambda item: len(item[0]),
        reverse=True,
    )
    for token, original in replacements:
        text = text.replace(token, original)
    return text


def deobfuscate_container(container, hdss_map: HdssMap) -> None:
    from hdss.minify.dict_codec import decode_indexes

    dictionary = container.bytecode_dictionary

    for record in container.records:
        body = record.body
        if dictionary is not None and record.encoding == "bytecode":
            body = decode_indexes(dictionary, body)
        record.body = normalize_body(deobfuscate_text(body, hdss_map))
        record.encoding = "source"
        if record.path != "@manifest":
            record.path = resolve_record_path(record.path, hdss_map)

    manifest_rec = container.manifest_record()
    if manifest_rec is not None:
        manifest = parse_manifest(manifest_rec.body)
        manifest_rec.body = emit_manifest(manifest)

    container.bytecode_dictionary = None
