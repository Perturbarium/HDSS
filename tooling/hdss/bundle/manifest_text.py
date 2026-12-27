from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class AnchorEntry:
    id: str
    ulm: str | None = None
    uio_frame: str | None = None
    uio_schema: str | None = None
    uio_junction: str | None = None
    uim_slots: list[str] = field(default_factory=list)


@dataclass
class ManifestData:
    aio_version: str = "1"
    hdss_spec_version: str = "0.6.0"
    package_id: str = ""
    created_at: str = ""
    root_digest: str = ""
    members: list[str] = field(default_factory=list)
    domains: list[str] = field(default_factory=list)
    surfaces: list[str] = field(default_factory=list)
    io_namespaces: list[str] = field(default_factory=list)
    services: list[str] = field(default_factory=list)
    entities: list[str] = field(default_factory=list)
    anchors: list[AnchorEntry] = field(default_factory=list)
    environment_slots: list[dict[str, Any]] = field(default_factory=list)
    member_digests: dict[str, str] = field(default_factory=dict)
    member_subsets: list[str] = field(default_factory=list)


def _parse_anchor_block(lines: list[str], start: int) -> tuple[AnchorEntry, int]:
    header = lines[start]
    _, anchor_id = header.split(":", 1)
    anchor = AnchorEntry(id=anchor_id.strip())
    i = start + 1
    while i < len(lines):
        line = lines[i]
        if not line.startswith("  ") and ":" in line and not line.startswith(" "):
            break
        stripped = line.strip()
        if stripped.startswith("ulm:"):
            anchor.ulm = stripped.split(":", 1)[1].strip()
        elif stripped.startswith("uio_frame:"):
            anchor.uio_frame = stripped.split(":", 1)[1].strip()
        elif stripped.startswith("uio_schema:"):
            anchor.uio_schema = stripped.split(":", 1)[1].strip()
        elif stripped.startswith("uio_junction:"):
            anchor.uio_junction = stripped.split(":", 1)[1].strip()
        elif stripped.startswith("uim_slots:"):
            slots = stripped.split(":", 1)[1].strip()
            anchor.uim_slots = [s.strip() for s in slots.split(",") if s.strip()]
        i += 1
    return anchor, i


_COMPACT_TO_KEY = {
    "A": "aio_version",
    "B": "hdss_spec_version",
    "C": "package_id",
    "D": "created_at",
    "R": "root_digest",
    "M": "member",
    "O": "domain",
    "S": "surface",
    "I": "io_namespace",
    "V": "service",
    "E": "entity",
    "G": "digest",
    "N": "env_slot",
    "H": "anchor",
    "P": "provider_kind",
    "Q": "required",
    "U": "ulm",
    "F": "uio_frame",
    "Y": "uio_schema",
    "J": "uio_junction",
    "T": "uim_slots",
}

_KEY_TO_COMPACT = {value: key for key, value in _COMPACT_TO_KEY.items()}

_SUBSET_TO_CODE = {
    "ulm": "u",
    "uio": "i",
    "uim": "m",
    "manifest": "y",
}
_KIND_TO_CODE = {
    "presentation": "p",
    "environment_schema": "e",
}


def _subset_code(subset: str | None, kind: str | None = None) -> str:
    if kind in _KIND_TO_CODE:
        return _KIND_TO_CODE[kind]
    return _SUBSET_TO_CODE.get(subset or "", "y")


def _subset_from_code(code: str) -> tuple[str, str | None]:
    if code == "p":
        return "manifest", "presentation"
    if code == "e":
        return "manifest", "environment_schema"
    subset = {"u": "ulm", "i": "uio", "m": "uim", "y": "manifest"}.get(code, "manifest")
    return subset, None


def _is_compact_manifest(body: str) -> bool:
    for line in body.splitlines():
        if not line.strip() or line.startswith(" "):
            continue
        if line.startswith("anchor:"):
            return False
        key = line.split(":", 1)[0]
        return len(key) == 1 and key in _COMPACT_TO_KEY
    return False


def _parse_compact_anchor_block(lines: list[str], start: int) -> tuple[AnchorEntry, int]:
    header = lines[start]
    _, anchor_id = header.split(":", 1)
    anchor = AnchorEntry(id=anchor_id.strip())
    i = start + 1
    while i < len(lines):
        line = lines[i]
        if not line.startswith("  ") and ":" in line and not line.startswith(" "):
            break
        stripped = line.strip()
        if ":" not in stripped:
            i += 1
            continue
        key, value = stripped.split(":", 1)
        key = _COMPACT_TO_KEY.get(key, key)
        value = value.strip()
        if key == "ulm":
            anchor.ulm = value
        elif key == "uio_frame":
            anchor.uio_frame = value
        elif key == "uio_schema":
            anchor.uio_schema = value
        elif key == "uio_junction":
            anchor.uio_junction = value
        elif key == "uim_slots":
            anchor.uim_slots = [slot.strip() for slot in value.split(",") if slot.strip()]
        i += 1
    return anchor, i


def parse_manifest(body: str) -> ManifestData:
    if _is_compact_manifest(body):
        return _parse_compact_manifest(body)
    return _parse_verbose_manifest(body)


def _parse_verbose_manifest(body: str) -> ManifestData:
    manifest = ManifestData()
    lines = body.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        if not line.strip():
            i += 1
            continue
        if line.startswith("anchor:"):
            anchor, i = _parse_anchor_block(lines, i)
            manifest.anchors.append(anchor)
            continue
        if ":" not in line:
            i += 1
            continue
        key, value = line.split(":", 1)
        key = key.strip()
        value = value.strip()
        if key == "aio_version":
            manifest.aio_version = value
        elif key == "hdss_spec_version":
            manifest.hdss_spec_version = value
        elif key == "package_id":
            manifest.package_id = value
        elif key == "created_at":
            manifest.created_at = value
        elif key == "root_digest":
            manifest.root_digest = value
        elif key == "member":
            if ":" in value:
                path, subset_code = value.split(":", 1)
                manifest.members.append(path)
                manifest.member_subsets.append(subset_code)
            else:
                manifest.members.append(value)
        elif key == "domain":
            manifest.domains.append(value)
        elif key == "surface":
            manifest.surfaces.append(value)
        elif key == "io_namespace":
            manifest.io_namespaces.append(value)
        elif key == "service":
            manifest.services.append(value)
        elif key == "entity":
            manifest.entities.append(value)
        elif key == "digest":
            parts = value.split(None, 1)
            if len(parts) == 2:
                manifest.member_digests[parts[0]] = parts[1]
        i += 1
    return manifest


def _parse_compact_manifest(body: str) -> ManifestData:
    manifest = ManifestData()
    lines = body.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        if not line.strip():
            i += 1
            continue
        if line.startswith("H:"):
            anchor, i = _parse_compact_anchor_block(lines, i)
            manifest.anchors.append(anchor)
            continue
        if ":" not in line:
            i += 1
            continue
        key, value = line.split(":", 1)
        key = _COMPACT_TO_KEY.get(key, key)
        value = value.strip()
        if key == "aio_version":
            manifest.aio_version = value
        elif key == "hdss_spec_version":
            manifest.hdss_spec_version = value
        elif key == "package_id":
            manifest.package_id = value
        elif key == "created_at":
            manifest.created_at = value
        elif key == "root_digest":
            manifest.root_digest = value
        elif key == "member":
            if ":" in value:
                path, subset_code = value.split(":", 1)
                manifest.members.append(path)
                manifest.member_subsets.append(subset_code)
            else:
                manifest.members.append(value)
        elif key == "domain":
            manifest.domains.append(value)
        elif key == "surface":
            manifest.surfaces.append(value)
        elif key == "io_namespace":
            manifest.io_namespaces.append(value)
        elif key == "service":
            manifest.services.append(value)
        elif key == "entity":
            manifest.entities.append(value)
        elif key == "digest":
            parts = value.split(None, 1)
            if len(parts) == 2:
                manifest.member_digests[parts[0]] = parts[1]
        elif key == "env_slot":
            manifest.environment_slots.append({"ontology": value})
        elif key == "provider_kind":
            if manifest.environment_slots:
                manifest.environment_slots[-1]["provider_kind"] = value
        elif key == "required" and value == "true":
            if manifest.environment_slots:
                manifest.environment_slots[-1]["required"] = True
        i += 1
    return manifest


def emit_manifest_compact(
    manifest: ManifestData,
    member_specs: list[tuple[str, str, str | None]] | None = None,
) -> str:
    lines = [
        f"A:{manifest.aio_version}",
        f"B:{manifest.hdss_spec_version}",
        f"C:{manifest.package_id}",
        f"D:{manifest.created_at}",
        f"R:{manifest.root_digest}",
        "",
    ]
    if member_specs is not None:
        for path, subset, kind in member_specs:
            lines.append(f"M:{path}:{_subset_code(subset, kind)}")
    else:
        for index, member in enumerate(manifest.members):
            if index < len(manifest.member_subsets):
                lines.append(f"M:{member}:{manifest.member_subsets[index]}")
            else:
                lines.append(f"M:{member}")
    lines.append("")
    for domain in manifest.domains:
        lines.append(f"O:{domain}")
    for surface in manifest.surfaces:
        lines.append(f"S:{surface}")
    for io_ns in manifest.io_namespaces:
        lines.append(f"I:{io_ns}")
    for service in manifest.services:
        lines.append(f"V:{service}")
    for entity in manifest.entities:
        lines.append(f"E:{entity}")
    for path, digest in manifest.member_digests.items():
        lines.append(f"G:{path} {digest}")
    if manifest.environment_slots:
        lines.append("")
        for slot in manifest.environment_slots:
            ontology = slot.get("ontology", "")
            lines.append(f"N:{ontology}")
            pk = slot.get("provider_kind")
            if pk:
                lines.append(f"  P:{pk}")
            if slot.get("required"):
                lines.append("  Q:true")
    if manifest.anchors:
        lines.append("")
    for anchor in manifest.anchors:
        lines.append(f"H:{anchor.id}")
        if anchor.ulm:
            lines.append(f"  U:{anchor.ulm}")
        if anchor.uio_frame:
            lines.append(f"  F:{anchor.uio_frame}")
        if anchor.uio_schema:
            lines.append(f"  Y:{anchor.uio_schema}")
        if anchor.uio_junction:
            lines.append(f"  J:{anchor.uio_junction}")
        if anchor.uim_slots:
            lines.append(f"  T:{','.join(anchor.uim_slots)}")
    return "\n".join(lines).rstrip("\n") + "\n"


def emit_manifest(manifest: ManifestData) -> str:
    lines = [
        f"aio_version: {manifest.aio_version}",
        f"hdss_spec_version: {manifest.hdss_spec_version}",
        f"package_id: {manifest.package_id}",
        f"created_at: {manifest.created_at}",
        f"root_digest: {manifest.root_digest}",
        "",
    ]
    for member in manifest.members:
        lines.append(f"member: {member}")
    lines.append("")
    for domain in manifest.domains:
        lines.append(f"domain: {domain}")
    for surface in manifest.surfaces:
        lines.append(f"surface: {surface}")
    for io_ns in manifest.io_namespaces:
        lines.append(f"io_namespace: {io_ns}")
    for service in manifest.services:
        lines.append(f"service: {service}")
    for entity in manifest.entities:
        lines.append(f"entity: {entity}")
    for path, digest in manifest.member_digests.items():
        lines.append(f"digest: {path} {digest}")
    if manifest.environment_slots:
        lines.append("")
        for slot in manifest.environment_slots:
            ontology = slot.get("ontology", "")
            lines.append(f"env_slot: {ontology}")
            pk = slot.get("provider_kind")
            if pk:
                lines.append(f"  provider_kind: {pk}")
            if slot.get("required"):
                lines.append("  required: true")
    if manifest.anchors:
        lines.append("")
    for anchor in manifest.anchors:
        lines.append(f"anchor: {anchor.id}")
        if anchor.ulm:
            lines.append(f"  ulm: {anchor.ulm}")
        if anchor.uio_frame:
            lines.append(f"  uio_frame: {anchor.uio_frame}")
        if anchor.uio_schema:
            lines.append(f"  uio_schema: {anchor.uio_schema}")
        if anchor.uio_junction:
            lines.append(f"  uio_junction: {anchor.uio_junction}")
        if anchor.uim_slots:
            lines.append(f"  uim_slots: {','.join(anchor.uim_slots)}")
    return "\n".join(lines).rstrip("\n") + "\n"
