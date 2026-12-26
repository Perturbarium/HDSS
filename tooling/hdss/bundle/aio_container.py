from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from hdss.aio.digest import member_digest, root_digest
from hdss.bundle.constants import GRAMMAR_MAP
from hdss.bundle.manifest_text import ManifestData, parse_manifest
from hdss.bundle.record import AioRecord, parse_records, serialize_records
from hdss.bundle.wire import aio_wire_for_records


MANIFEST_PATH = "@manifest"


@dataclass
class AioContainer:
    path: Path | None = None
    records: list[AioRecord] = field(default_factory=list)
    bytecode_dictionary: list[str] | None = None

    def manifest_record(self) -> AioRecord | None:
        for record in self.records:
            if record.path == MANIFEST_PATH:
                return record
        return None

    def manifest(self) -> ManifestData:
        from hdss.bundle.wire import is_bytecode_encoding
        from hdss.minify.dict_codec import decode_indexes

        rec = self.manifest_record()
        if rec is None:
            return ManifestData()
        body = rec.body
        if is_bytecode_encoding(rec.encoding) and self.bytecode_dictionary is not None:
            body = decode_indexes(self.bytecode_dictionary, body)
        return parse_manifest(body)

    def member_records(self) -> list[AioRecord]:
        return [r for r in self.records if r.path != MANIFEST_PATH]

    def record_by_path(self, path: str) -> AioRecord | None:
        for record in self.records:
            if record.path == path:
                return record
        return None

    def aio_digest(self) -> str:
        wire = aio_wire_for_records(self.records)
        use_bytecode = (
            self.bytecode_dictionary is not None
            and all(record.encoding == "bytecode" for record in self.records)
        )
        return member_digest(
            serialize_records(
                self.records,
                wire=wire,
                bytecode_dictionary=self.bytecode_dictionary if use_bytecode else None,
            ).encode("utf-8")
        )

    def recompute_manifest_digests(self) -> None:
        from hdss.bundle.wire import is_bytecode_encoding
        from hdss.bundle.manifest_text import emit_manifest_compact
        from hdss.minify.dict_codec import decode_indexes, encode_text_with_dictionary

        manifest_rec = self.manifest_record()
        if manifest_rec is None:
            return
        body = manifest_rec.body
        if is_bytecode_encoding(manifest_rec.encoding) and self.bytecode_dictionary is not None:
            body = decode_indexes(self.bytecode_dictionary, body)
        manifest = parse_manifest(body)
        digests: list[str] = []
        manifest.member_digests = {}
        for record in self.member_records():
            record.ensure_digest()
            manifest.member_digests[record.path] = record.digest or ""
            digests.append(record.digest or "")
        manifest.root_digest = root_digest(digests) if digests else ""
        plaintext = emit_manifest_body(manifest)
        if is_bytecode_encoding(manifest_rec.encoding) and self.bytecode_dictionary is not None:
            member_specs = [
                (record.path, record.subset or "", record.kind)
                for record in self.member_records()
            ]
            manifest_rec.body = encode_text_with_dictionary(
                self.bytecode_dictionary,
                emit_manifest_compact(manifest, member_specs),
            )
            self.bytecode_dictionary = self.bytecode_dictionary
        else:
            manifest_rec.body = plaintext
        manifest_rec.ensure_digest()

    def ordered_member_paths(self) -> list[str]:
        order: list[str] = []
        for pattern in ("logic/", "io/", "interface/"):
            paths = sorted(
                r.path for r in self.member_records() if r.path.startswith(pattern)
            )
            order.extend(paths)
        for fixed in ("presentation.yaml", "environment.schema.yaml"):
            if self.record_by_path(fixed):
                order.append(fixed)
        return order


def emit_manifest_body(manifest: ManifestData) -> str:
    from hdss.bundle.manifest_text import emit_manifest

    return emit_manifest(manifest)


def load_aio(path: Path) -> AioContainer:
    from hdss.bundle.record import records_from_bytecode_file
    from hdss.minify.dict_codec import is_bytecode_two_line_file, parse_bytecode_file, split_aio_dictionary

    text = path.read_text(encoding="utf-8")
    if is_bytecode_two_line_file(text):
        dictionary, payloads = parse_bytecode_file(text)
        records = records_from_bytecode_file(dictionary, payloads)
        return AioContainer(path=path, records=records, bytecode_dictionary=dictionary)
    dictionary, remainder = split_aio_dictionary(text)
    records = parse_records(remainder)
    return AioContainer(path=path, records=records, bytecode_dictionary=dictionary)


def save_aio(container: AioContainer, path: Path) -> None:
    if container.bytecode_dictionary is None:
        container.recompute_manifest_digests()
    path.write_text(
        serialize_records(
            container.records,
            bytecode_dictionary=container.bytecode_dictionary,
        ),
        encoding="utf-8",
    )
    container.path = path


def build_container_from_members(
    manifest: ManifestData,
    members: list[tuple[str, str, str, str | None]],
) -> AioContainer:
    """members: (path, body, subset, kind)"""
    records: list[AioRecord] = []
    manifest_body = emit_manifest_body(manifest)
    manifest_rec = AioRecord(
        path=MANIFEST_PATH,
        body=manifest_body,
        encoding="source",
        subset="manifest",
    )
    records.append(manifest_rec)
    for path, body, subset, kind in members:
        grammar = GRAMMAR_MAP.get(subset)
        records.append(
            AioRecord(
                path=path,
                body=body,
                encoding="source",
                subset=subset,
                grammar=grammar,
                kind=kind,
            )
        )
    container = AioContainer(records=records)
    container.recompute_manifest_digests()
    return container
