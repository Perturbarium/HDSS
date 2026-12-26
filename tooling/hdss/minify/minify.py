from __future__ import annotations

import os
import tempfile
from pathlib import Path

from hdss.aio.digest import member_digest
from hdss.aio.paths import min_aio_path, paired_map_path
from hdss.bundle.aio_container import load_aio
from hdss.bundle.record import check_body_delimiters, normalize_body
from hdss.diagnostics import Diagnostic, Severity
from hdss.minify.abbrev import strip_comments_and_collapse
from hdss.minify.codec import minify_markup
from hdss.minify.dict_codec import (
    build_shared_dictionary,
    decode_indexes,
    encode_indexes,
    encode_text_with_dictionary,
)
from hdss.minify.manifest import apply_symbols_to_text
from hdss.minify.obfuscate import apply_obfuscation
from hdss.minify.map_text import (
    HdssMap,
    MapSymbolEntry,
    load_map,
    serialize_map,
)


MARKUP_SUBSETS = frozenset({"ulm", "uio", "uim"})


def _minify_non_markup_records(container, symbols: list) -> None:
    manifest_rec = container.manifest_record()
    if manifest_rec is not None and manifest_rec.body:
        manifest_rec.body = apply_symbols_to_text(
            normalize_body(manifest_rec.body),
            symbols,
        )

    for record in container.member_records():
        if record.subset in MARKUP_SUBSETS:
            continue
        if record.body:
            record.body = strip_comments_and_collapse(normalize_body(record.body))


def _bytecode_text_order(records: list) -> list:
    manifest = [r for r in records if r.path == "@manifest"]
    markup = [r for r in records if r.subset in MARKUP_SUBSETS]
    other = [
        r
        for r in records
        if r.path != "@manifest" and r.subset not in MARKUP_SUBSETS
    ]
    return markup + other + manifest


def _apply_file_bytecode(container) -> None:
    records = [r for r in container.records if r.body]
    ordered = _bytecode_text_order(records)
    plaintexts = [normalize_body(r.body) for r in ordered]
    dictionary, index_lists = build_shared_dictionary(plaintexts)
    index_by_path = {record.path: indexes for record, indexes in zip(ordered, index_lists)}
    for record in records:
        indexes = index_by_path[record.path]
        record.body = encode_indexes(indexes)
        record.encoding = "bytecode"
        record.ensure_digest()
    container.bytecode_dictionary = dictionary
    _refresh_manifest_bytecode(container)


def _refresh_manifest_bytecode(container) -> None:
    from hdss.aio.digest import root_digest
    from hdss.bundle.manifest_text import emit_manifest_compact, parse_manifest

    manifest_rec = container.manifest_record()
    dictionary = container.bytecode_dictionary
    if manifest_rec is None or dictionary is None:
        return
    body = decode_indexes(dictionary, manifest_rec.body)
    manifest = parse_manifest(body)
    digests: list[str] = []
    manifest.member_digests = {}
    for record in container.member_records():
        record.ensure_digest()
        manifest.member_digests[record.path] = record.digest or ""
        digests.append(record.digest or "")
    manifest.root_digest = root_digest(digests) if digests else ""
    member_specs = [
        (record.path, record.subset or "", record.kind)
        for record in container.member_records()
    ]
    manifest_rec.body = encode_text_with_dictionary(
        dictionary,
        emit_manifest_compact(manifest, member_specs),
    )
    manifest_rec.encoding = "bytecode"
    manifest_rec.ensure_digest()
    container.bytecode_dictionary = dictionary


def minify_aio(
    aio_path: Path,
    *,
    output_aio: Path | None = None,
    map_path: Path | None = None,
    check: bool = False,
) -> list[Diagnostic]:
    diagnostics: list[Diagnostic] = []
    aio_path = aio_path.resolve()
    output_aio = (output_aio or min_aio_path(aio_path)).resolve()
    map_path = (map_path or paired_map_path(output_aio)).resolve()

    try:
        container = load_aio(aio_path)
    except (ValueError, OSError) as exc:
        return [
            Diagnostic(
                code="AIO007",
                severity=Severity.ERROR,
                message=f"Failed to load .aio: {exc}",
                path=str(aio_path),
            )
        ]

    hdss_map = HdssMap()
    if map_path.is_file():
        try:
            hdss_map = load_map(map_path)
        except (ValueError, OSError) as exc:
            diagnostics.append(
                Diagnostic(
                    code="MIN002",
                    severity=Severity.ERROR,
                    message=f"Failed to load .map: {exc}",
                    path=str(map_path),
                )
            )
            return diagnostics

    manifest = container.manifest()
    hdss_map.package_id = manifest.package_id
    hdss_map.aio = output_aio.name
    hdss_map.symbols = []

    source_by_path: dict[str, str] = {}

    for record in container.member_records():
        if record.subset in MARKUP_SUBSETS:
            source_by_path[record.path] = normalize_body(record.body)

    for record in container.member_records():
        if record.subset not in MARKUP_SUBSETS:
            continue
        if record.encoding == "minified" and not check:
            continue
        original = source_by_path[record.path]

        try:
            result = minify_markup(original, record.subset or "")
        except Exception as exc:  # noqa: BLE001
            diagnostics.append(
                Diagnostic(
                    code="MIN001",
                    severity=Severity.ERROR,
                    message=f"Minify failed for {record.path}: {exc}",
                    path=record.path,
                )
            )
            continue

        delim_errors = check_body_delimiters(result.minified, record.path)
        for msg in delim_errors:
            diagnostics.append(
                Diagnostic(
                    code="MIN007",
                    severity=Severity.ERROR,
                    message=msg,
                    path=record.path,
                )
            )
        if delim_errors:
            continue

        record.body = result.minified
        record.encoding = "minified"

        for token, original_text in result.symbols.items():
            hdss_map.symbols.append(
                MapSymbolEntry(
                    path=record.path,
                    subset=record.subset or "",
                    token=token,
                    original=original_text,
                )
            )

    if any(d.severity == Severity.ERROR for d in diagnostics):
        return diagnostics

    for record in container.member_records():
        if record.subset in MARKUP_SUBSETS:
            continue
        if record.body:
            source_by_path[record.path] = normalize_body(record.body)

    container.recompute_manifest_digests()
    manifest_rec = container.manifest_record()
    if manifest_rec is not None:
        source_by_path["@manifest"] = normalize_body(manifest_rec.body)

    _minify_non_markup_records(container, hdss_map.symbols)
    apply_obfuscation(container, hdss_map)
    _apply_file_bytecode(container)

    hdss_map.aio_digest = container.aio_digest()

    if check:
        from hdss.bundle.manifest_text import emit_manifest, parse_manifest
        from hdss.minify.deobfuscate import deobfuscate_text
        from hdss.minify.dict_codec import decode_indexes
        from hdss.minify.map_text import resolve_record_path

        dictionary = container.bytecode_dictionary
        for real_path, original in source_by_path.items():
            if real_path == "@manifest":
                record = container.manifest_record()
            else:
                record = next(
                    (
                        candidate
                        for candidate in container.member_records()
                        if resolve_record_path(candidate.path, hdss_map) == real_path
                    ),
                    None,
                )
            if record is None:
                diagnostics.append(
                    Diagnostic(
                        code="MIN004",
                        severity=Severity.ERROR,
                        message=f"Round-trip source preservation failed for {real_path}",
                        path=real_path,
                    )
                )
                continue
            body = record.body
            if dictionary is not None:
                body = decode_indexes(dictionary, body)
            body = normalize_body(deobfuscate_text(body, hdss_map))
            if real_path == "@manifest":
                body = emit_manifest(parse_manifest(body))
            if body != original:
                diagnostics.append(
                    Diagnostic(
                        code="MIN004",
                        severity=Severity.ERROR,
                        message=f"Round-trip source preservation failed for {real_path}",
                        path=real_path,
                    )
                )
        return diagnostics

    _atomic_write_pair(output_aio, map_path, container, hdss_map)
    return diagnostics


def _atomic_write_pair(aio_path: Path, map_path: Path, container, hdss_map: HdssMap) -> None:
    aio_text = _serialize_container(container)
    from hdss.bundle.wire import WIRE_MINIFIED

    map_text = serialize_map(hdss_map, wire=WIRE_MINIFIED)
    parent = aio_path.parent
    parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=parent, delete=False) as af:
        af.write(aio_text)
        aio_tmp = af.name
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=parent, delete=False) as mf:
        mf.write(map_text)
        map_tmp = mf.name
    os.replace(aio_tmp, aio_path)
    os.replace(map_tmp, map_path)


def _serialize_container(container) -> str:
    from hdss.bundle.record import serialize_records
    from hdss.bundle.wire import WIRE_MINIFIED

    return serialize_records(
        container.records,
        wire=WIRE_MINIFIED,
        bytecode_dictionary=container.bytecode_dictionary,
    )
