from __future__ import annotations

from pathlib import Path

from hdss.aio.paths import paired_map_path
from hdss.bundle.aio_container import load_aio
from hdss.bundle.wire import is_minified_encoding
from hdss.diagnostics import Diagnostic, Severity
from hdss.minify.deobfuscate import deobfuscate_container
from hdss.minify.map_text import load_map


def unpack_aio(
    aio_path: Path,
    output_dir: Path,
    *,
    map_path: Path | None = None,
) -> list[Diagnostic]:
    diagnostics: list[Diagnostic] = []
    aio_path = aio_path.resolve()
    output_dir = output_dir.resolve()
    map_path = map_path or paired_map_path(aio_path)

    try:
        container = load_aio(aio_path)
    except (ValueError, OSError) as exc:
        return [
            Diagnostic(
                code="AIO007",
                severity=Severity.ERROR,
                message=str(exc),
                path=str(aio_path),
            )
        ]

    has_minified = any(is_minified_encoding(r.encoding) for r in container.member_records())
    if has_minified:
        if not map_path.is_file():
            return [
                Diagnostic(
                    code="AIO011",
                    severity=Severity.ERROR,
                    message="--map required to unpack minified records",
                    path=str(map_path),
                )
            ]
        hdss_map = load_map(map_path)
        if not hdss_map.symbols:
            return [
                Diagnostic(
                    code="AIO011",
                    severity=Severity.ERROR,
                    message="Map has no replacement table",
                    path=str(map_path),
                )
            ]
        deobfuscate_container(container, hdss_map)

    output_dir.mkdir(parents=True, exist_ok=True)
    for record in container.member_records():
        out_path = output_dir / record.path
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(record.body, encoding="utf-8")

    return diagnostics
