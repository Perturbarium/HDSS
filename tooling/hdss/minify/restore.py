from __future__ import annotations

import os
import tempfile
from pathlib import Path

from hdss.aio.paths import is_min_aio, paired_map_path, source_aio_from_min
from hdss.bundle.aio_container import load_aio, save_aio
from hdss.diagnostics import Diagnostic, Severity
from hdss.minify.deobfuscate import deobfuscate_container
from hdss.minify.map_text import HdssMap, load_map, serialize_map


def unminify_aio(
    aio_path: Path,
    *,
    map_path: Path | None = None,
    output: Path | None = None,
) -> list[Diagnostic]:
    diagnostics: list[Diagnostic] = []
    aio_path = aio_path.resolve()
    target_aio = output or (source_aio_from_min(aio_path) if is_min_aio(aio_path) else aio_path)
    map_path = map_path or paired_map_path(aio_path)

    if not map_path.is_file():
        return [
            Diagnostic(
                code="MIN002",
                severity=Severity.ERROR,
                message=f"Missing map file: {map_path}",
                path=str(map_path),
            )
        ]

    try:
        container = load_aio(aio_path)
        hdss_map = load_map(map_path)
    except (ValueError, OSError) as exc:
        return [
            Diagnostic(
                code="MIN002",
                severity=Severity.ERROR,
                message=str(exc),
            )
        ]

    if hdss_map.aio_digest and hdss_map.aio_digest != container.aio_digest():
        diagnostics.append(
            Diagnostic(
                code="AIO010",
                severity=Severity.ERROR,
                message="Map aio_digest does not match .aio file",
                path=str(map_path),
            )
        )
        return diagnostics

    if not hdss_map.symbols:
        return [
            Diagnostic(
                code="MIN002",
                severity=Severity.ERROR,
                message="Map has no replacement table",
                path=str(map_path),
            )
        ]

    deobfuscate_container(container, hdss_map)
    container.recompute_manifest_digests()
    stub_map = HdssMap(
        package_id=hdss_map.package_id,
        aio=hdss_map.aio,
        aio_digest=container.aio_digest(),
    )

    if target_aio == aio_path:
        _atomic_write_pair(target_aio, map_path, container, stub_map)
    else:
        save_aio(container, target_aio)

    return diagnostics


def _atomic_write_pair(aio_path: Path, map_path: Path, container, hdss_map: HdssMap) -> None:
    from hdss.bundle.record import serialize_records
    from hdss.bundle.wire import WIRE_SOURCE

    aio_text = serialize_records(container.records, wire=WIRE_SOURCE)
    map_text = serialize_map(hdss_map, wire=WIRE_SOURCE)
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
