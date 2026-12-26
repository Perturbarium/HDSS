from __future__ import annotations

import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from hdss.aio.digest import member_digest
from hdss.bundle.aio_container import build_container_from_members
from hdss.bundle.record import normalize_body, serialize_records
from hdss.bundle.manifest_text import AnchorEntry, ManifestData, emit_manifest
from hdss.diagnostics import Diagnostic, Severity
from hdss.lint.runner import build_package_index, lint_package
from hdss.manifest.discover import discover_package
from hdss.aio.paths import min_aio_path, paired_map_path
from hdss.minify.minify import minify_aio
from hdss.symbols.anchors import build_anchors


def _basename_output(output: Path | None, root: Path, package_id: str | None) -> Path:
    if output is not None:
        stem = str(output)
        if stem.endswith(".aio"):
            stem = stem[:-4]
        return Path(stem)
    name = root.name.replace("_", "-")
    if package_id:
        slug = package_id.split(":")[-1].split("@")[0]
        return Path(slug)
    return Path(name)


def pack_package(
    path,
    *,
    output: Path | None = None,
    package_id: str | None = None,
    dry_run: bool = False,
) -> list[Diagnostic]:
    root = Path(path)
    diagnostics = lint_package(root, check_anchors=False)
    if any(d.severity == Severity.ERROR for d in diagnostics):
        return diagnostics

    package, discover_diags = discover_package(root)
    diagnostics.extend(discover_diags)
    if package is None:
        return diagnostics

    pkg_index = build_package_index(package)
    surfaces: list[str] = []
    from hdss.parse.uim.parse import parse_uim

    for uim_member in package.uim_files:
        try:
            uim = parse_uim(uim_member.text, path=uim_member.rel_path)
            if uim.surface.name:
                surfaces.append(uim.surface.name)
        except Exception:  # noqa: BLE001
            pass
    pkg_name = root.name.replace("_", "-")
    pid = package_id or f"urn:hdss:{pkg_name}@1.0.0"

    def _sort_key(m):
        rel = m.rel_path
        if rel.startswith("logic/"):
            return (0, rel)
        if rel.startswith("io/"):
            return (1, rel)
        if rel.startswith("interface/"):
            return (2, rel)
        if rel == "presentation.yaml":
            return (3, rel)
        if rel == "environment.schema.yaml":
            return (4, rel)
        return (5, rel)

    sorted_members = sorted(package.members, key=_sort_key)
    members_data: list[tuple[str, str, str, str | None]] = []
    member_paths: list[str] = []
    for member in sorted_members:
        body = normalize_body(member.data.decode("utf-8"))
        members_data.append((member.rel_path, body, member.subset, member.kind))
        member_paths.append(member.rel_path)

    anchor_dicts = build_anchors(pkg_index)
    anchors = []
    for a in anchor_dicts:
        entry = AnchorEntry(id=a["id"], ulm=a.get("ulm"))
        uio = a.get("uio") or {}
        entry.uio_frame = uio.get("frame")
        entry.uio_schema = uio.get("schema")
        entry.uio_junction = uio.get("junction")
        uim = a.get("uim") or {}
        entry.uim_slots = uim.get("slots", [])
        anchors.append(entry)

    env_slots = []
    if package.environment_schema:
        import yaml

        schema = yaml.safe_load(package.environment_schema.text) or {}
        for binding in schema.get("infrastructure_bindings", []):
            env_slots.append(
                {
                    "ontology": binding.get("ontology", ""),
                    "provider_kind": binding.get("provider_kind"),
                    "required": binding.get("required", False),
                }
            )

    manifest = ManifestData(
        aio_version="1",
        hdss_spec_version="0.5.0",
        package_id=pid,
        created_at=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        members=member_paths,
        domains=sorted(pkg_index.domains or ({pkg_index.ulm.domain} if pkg_index.ulm else set())),
        surfaces=surfaces or ([pkg_index.uim.surface] if pkg_index.uim else []),
        io_namespaces=[pkg_index.uio.io_namespace] if pkg_index.uio else [],
        services=sorted(pkg_index.ulm.services if pkg_index.ulm else []),
        entities=sorted(pkg_index.ulm.entities if pkg_index.ulm else []),
        anchors=anchors,
        environment_slots=env_slots,
    )

    container = build_container_from_members(manifest, members_data)
    basename = _basename_output(output, root, package_id)
    aio_path = basename.with_suffix(".aio")
    min_path = min_aio_path(aio_path)
    map_path = paired_map_path(min_path)

    if dry_run:
        return diagnostics

    parent = aio_path.parent
    if str(parent) not in ("", "."):
        parent.mkdir(parents=True, exist_ok=True)

    aio_text = serialize_records(container.records)
    _write_text_atomic(aio_path, aio_text)

    minify_diags = minify_aio(aio_path, output_aio=min_path, map_path=map_path)
    diagnostics.extend(minify_diags)
    return diagnostics


def _write_text_atomic(path: Path, text: str) -> None:
    parent = path.parent
    parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=parent, delete=False) as handle:
        handle.write(text)
        tmp = handle.name
    os.replace(tmp, path)
