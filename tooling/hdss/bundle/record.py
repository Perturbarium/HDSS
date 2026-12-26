from __future__ import annotations

from dataclasses import dataclass, field

from hdss.aio.digest import member_digest
from hdss.bundle.constants import FORBIDDEN_BODY_LINES
from hdss.bundle.wire import (
    WIRE_MINIFIED,
    WIRE_SOURCE,
    aio_wire,
    aio_wire_for_records,
    detect_aio_wire,
)


@dataclass
class AioRecord:
    path: str
    body: str
    encoding: str = "source"
    subset: str | None = None
    grammar: str | None = None
    kind: str | None = None
    digest: str | None = None
    headers: dict[str, str] = field(default_factory=dict)

    def body_bytes(self) -> bytes:
        return normalize_body(self.body).encode("utf-8")

    def compute_digest(self) -> str:
        return member_digest(self.body_bytes())

    def ensure_digest(self) -> None:
        self.digest = self.compute_digest()


def check_body_delimiters(body: str, path: str = "") -> list[str]:
    errors: list[str] = []
    for line in body.splitlines():
        if line in FORBIDDEN_BODY_LINES:
            errors.append(f"Forbidden delimiter line in body of {path}: {line}")
    return errors


def normalize_body(body: str) -> str:
    """Canonical body form for digest and storage."""
    return body.rstrip("\n")


def serialize_record(record: AioRecord, *, wire: str = WIRE_SOURCE) -> str:
    if record.digest is None:
        record.ensure_digest()
    markers = aio_wire(wire)
    lines = [markers.record_start, f"path: {record.path}"]
    if record.subset:
        lines.append(f"subset: {record.subset}")
    if record.grammar:
        lines.append(f"grammar: {record.grammar}")
    if record.kind:
        lines.append(f"kind: {record.kind}")
    lines.append(f"encoding: {record.encoding}")
    lines.append(f"digest: {record.digest}")
    for key, value in record.headers.items():
        if key not in {"path", "subset", "grammar", "kind", "encoding", "digest"}:
            lines.append(f"{key}: {value}")
    lines.append(markers.body_start)
    if record.body:
        lines.append(record.body)
    lines.append(markers.record_end)
    return "\n".join(lines) + "\n"


def parse_records(text: str) -> list[AioRecord]:
    wire = detect_aio_wire(text)
    markers = aio_wire(wire)
    records: list[AioRecord] = []
    pos = 0
    while True:
        start = text.find(markers.record_start, pos)
        if start < 0:
            break
        header_start = start + len(markers.record_start)
        if header_start < len(text) and text[header_start] == "\n":
            header_start += 1
        body_marker = text.find(markers.body_start, header_start)
        if body_marker < 0:
            raise ValueError("Malformed record: missing body start")
        header_block = text[header_start:body_marker].strip("\n")
        body_start = body_marker + len(markers.body_start)
        if body_start < len(text) and text[body_start] == "\n":
            body_start += 1
        end_marker = text.find(markers.record_end, body_start)
        if end_marker < 0:
            raise ValueError("Malformed record: missing end")
        body = text[body_start:end_marker]
        if body.startswith("\n"):
            body = body[1:]
        if body.endswith("\n"):
            body = body[:-1]
        headers: dict[str, str] = {}
        for line in header_block.splitlines():
            if ":" not in line:
                continue
            key, value = line.split(":", 1)
            headers[key.strip()] = value.strip()
        record = AioRecord(
            path=headers.get("path", ""),
            body=body,
            encoding=headers.get("encoding", "source"),
            subset=headers.get("subset"),
            grammar=headers.get("grammar"),
            kind=headers.get("kind"),
            digest=headers.get("digest"),
            headers=headers,
        )
        records.append(record)
        pos = end_marker + len(markers.record_end)
    return records


def record_metadata_for_path(path: str) -> tuple[str, str | None, str | None]:
    if path == "@manifest":
        return "manifest", None, None
    if path.startswith("logic/") and path.endswith(".ulm"):
        return "ulm", "ulm/1", None
    if path.startswith("io/") and path.endswith(".uio"):
        return "uio", "uio/1", None
    if path.startswith("interface/") and path.endswith(".uim"):
        return "uim", "uim/1", None
    if path == "presentation.yaml":
        return "manifest", "manifest/1", "presentation"
    if path == "environment.schema.yaml":
        return "manifest", "manifest/1", "environment_schema"
    return "manifest", "manifest/1", None


def records_from_bytecode_file(
    dictionary: list[str],
    payloads: list[list[int]],
) -> list[AioRecord]:
    from hdss.bundle.constants import GRAMMAR_MAP
    from hdss.bundle.manifest_text import parse_manifest
    from hdss.minify.dict_codec import decode_indexes, encode_indexes

    if not payloads:
        raise ValueError("Bytecode .aio requires at least a manifest payload")

    manifest_body = encode_indexes(payloads[0])
    subset, grammar, kind = record_metadata_for_path("@manifest")
    manifest_rec = AioRecord(
        path="@manifest",
        body=manifest_body,
        encoding="bytecode",
        subset=subset,
        grammar=grammar,
        kind=kind,
    )
    manifest_rec.ensure_digest()

    manifest = parse_manifest(decode_indexes(dictionary, manifest_body))
    records = [manifest_rec]
    for index, member_path in enumerate(manifest.members, start=1):
        if index >= len(payloads):
            raise ValueError(f"Bytecode .aio missing payload for member {member_path}")
        member_index = index - 1
        if member_index < len(manifest.member_subsets):
            from hdss.bundle.manifest_text import _subset_from_code

            subset, kind = _subset_from_code(manifest.member_subsets[member_index])
            grammar = GRAMMAR_MAP.get(subset)
        else:
            subset, grammar, kind = record_metadata_for_path(member_path)
        body = encode_indexes(payloads[index])
        digest = manifest.member_digests.get(member_path)
        rec = AioRecord(
            path=member_path,
            body=body,
            encoding="bytecode",
            subset=subset,
            grammar=grammar,
            kind=kind,
            digest=digest,
        )
        if rec.digest is None:
            rec.ensure_digest()
        records.append(rec)
    return records


def serialize_records(
    records: list[AioRecord],
    *,
    wire: str | None = None,
    bytecode_dictionary: list[str] | None = None,
) -> str:
    import json

    from hdss.minify.dict_codec import serialize_bytecode_file

    if bytecode_dictionary is not None and all(
        record.encoding == "bytecode" for record in records
    ):
        payloads = [json.loads(record.body) for record in records]
        return serialize_bytecode_file(bytecode_dictionary, payloads)
    resolved = wire if wire is not None else aio_wire_for_records(records)
    return "".join(serialize_record(r, wire=resolved) for r in records)
