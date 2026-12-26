from __future__ import annotations

from pathlib import Path

from hdss.aio.digest import member_digest, root_digest
from hdss.aio.paths import is_min_aio, paired_map_path
from hdss.bundle.aio_container import load_aio
from hdss.bundle.manifest_text import parse_manifest
from hdss.bundle.record import check_body_delimiters
from hdss.bundle.wire import is_minified_encoding
from hdss.diagnostics import Diagnostic, Severity
from hdss.manifest.discover import discover_package
from hdss.manifest.package import Package
from hdss.minify.map_text import load_map


SUPPORTED_AIO_VERSIONS = {"1"}


def verify_package(
    root_path,
    *,
    strict: bool = False,
    check_anchors: bool = False,
    map_path: Path | None = None,
) -> list[Diagnostic]:
    root = Path(root_path)
    diagnostics: list[Diagnostic] = []

    if root.is_file() and root.suffix == ".aio":
        return _verify_aio_file(root, map_path=map_path, check_anchors=check_anchors)

    package, discover_diags = discover_package(root)
    diagnostics.extend(discover_diags)
    if package is None:
        return diagnostics

    aio_file = _find_aio_in_dir(root)
    if aio_file:
        return _verify_aio_file(
            aio_file,
            map_path=map_path or aio_file.with_suffix(".map"),
            check_anchors=check_anchors,
        )

    diagnostics.append(
        Diagnostic(
            code="AIO005",
            severity=Severity.ERROR,
            message="No .aio file found; run hdss pack -o <basename>",
            path=str(root),
        )
    )
    return diagnostics


def _find_aio_in_dir(directory: Path) -> Path | None:
    candidates = sorted(
        p for p in directory.glob("*.aio") if not p.name.endswith(".min.aio")
    )
    if len(candidates) == 1:
        return candidates[0]
    for name in ("web_chat.aio", "game_auth.aio", "package.aio"):
        p = directory / name
        if p.is_file():
            return p
    return candidates[0] if candidates else None


def _verify_aio_file(
    aio_path: Path,
    *,
    map_path: Path | None = None,
    check_anchors: bool = False,
) -> list[Diagnostic]:
    diagnostics: list[Diagnostic] = []
    try:
        container = load_aio(aio_path)
    except (ValueError, OSError) as exc:
        return [
            Diagnostic(
                code="AIO007",
                severity=Severity.ERROR,
                message=f"Malformed .aio: {exc}",
                path=str(aio_path),
            )
        ]

    manifest_rec = container.manifest_record()
    if manifest_rec is None:
        diagnostics.append(
            Diagnostic(
                code="AIO009",
                severity=Severity.ERROR,
                message="Missing @manifest record",
                path=str(aio_path),
            )
        )
        return diagnostics

    manifest = container.manifest()
    if manifest.aio_version not in SUPPORTED_AIO_VERSIONS:
        diagnostics.append(
            Diagnostic(
                code="AIO006",
                severity=Severity.ERROR,
                message=f"Unknown aio_version: {manifest.aio_version}",
                path="@manifest",
            )
        )

    digests: list[str] = []
    has_minified = False
    for record in container.member_records():
        for msg in check_body_delimiters(record.body, record.path):
            diagnostics.append(
                Diagnostic(
                    code="MIN007",
                    severity=Severity.ERROR,
                    message=msg,
                    path=record.path,
                )
            )
        actual = member_digest(record.body_bytes())
        digests.append(actual)
        if record.digest and actual != record.digest:
            diagnostics.append(
                Diagnostic(
                    code="AIO008",
                    severity=Severity.ERROR,
                    message=f"Record digest mismatch for {record.path}",
                    path=record.path,
                )
            )
        if is_minified_encoding(record.encoding):
            has_minified = True

    if digests:
        actual_root = root_digest(digests)
        if manifest.root_digest and actual_root != manifest.root_digest:
            diagnostics.append(
                Diagnostic(
                    code="AIO002",
                    severity=Severity.ERROR,
                    message=f"Root digest mismatch: expected {manifest.root_digest}, got {actual_root}",
                    path="@manifest",
                )
            )

    _check_required_members_manifest(manifest, container, diagnostics)

    resolved_map = map_path
    if resolved_map is None and (is_min_aio(aio_path) or has_minified):
        resolved_map = paired_map_path(aio_path)
    if has_minified and resolved_map is not None and not resolved_map.is_file():
        diagnostics.append(
            Diagnostic(
                code="AIO011",
                severity=Severity.ERROR,
                message="--map required when package contains minified records",
                path=str(resolved_map),
            )
        )
    elif resolved_map is not None and resolved_map.is_file() and (has_minified or is_min_aio(aio_path)):
        try:
            hdss_map = load_map(resolved_map)
            if hdss_map.aio_digest and hdss_map.aio_digest != container.aio_digest():
                diagnostics.append(
                    Diagnostic(
                        code="AIO010",
                        severity=Severity.ERROR,
                        message="Map aio_digest does not match .aio",
                        path=str(resolved_map),
                    )
                )
            if has_minified and not hdss_map.symbols:
                diagnostics.append(
                    Diagnostic(
                        code="MIN002",
                        severity=Severity.ERROR,
                        message="Bytecode .aio requires a replacement table in .map",
                        path=str(resolved_map),
                    )
                )
        except (ValueError, OSError) as exc:
            diagnostics.append(
                Diagnostic(
                    code="MIN002",
                    severity=Severity.ERROR,
                    message=f"Malformed .map: {exc}",
                    path=str(resolved_map),
                )
            )

    if check_anchors:
        diagnostics.extend(_verify_manifest_anchors(container))

    return diagnostics


def _check_required_members_manifest(manifest, container, diagnostics: list[Diagnostic]) -> None:
    subsets = {r.subset for r in container.member_records()}
    for required in ("ulm", "uio", "uim"):
        if required not in subsets:
            diagnostics.append(
                Diagnostic(
                    code="AIO005",
                    severity=Severity.ERROR,
                    message=f"Missing required subset: {required}",
                )
            )
    kinds = {r.kind for r in container.member_records() if r.kind}
    if "presentation" not in kinds:
        diagnostics.append(
            Diagnostic(
                code="AIO005",
                severity=Severity.ERROR,
                message="Missing presentation.yaml",
            )
        )


def _verify_manifest_anchors(container) -> list[Diagnostic]:
    from hdss.symbols.anchors import verify_anchors

    manifest = container.manifest()
    package = _container_to_package(container)
    if package is None:
        return []
    return verify_anchors(package, manifest.anchors)


def _container_to_package(container) -> Package | None:
    from hdss.manifest.package import MemberFile

    members: list[MemberFile] = []
    for record in container.member_records():
        members.append(
            MemberFile(
                path=Path(record.path),
                rel_path=record.path,
                subset=record.subset or "manifest",
                kind=record.kind,
                data=record.body.encode("utf-8"),
            )
        )
    ulm = [m for m in members if m.subset == "ulm"]
    uio = [m for m in members if m.subset == "uio"]
    uim = [m for m in members if m.subset == "uim"]
    presentation = next((m for m in members if m.kind == "presentation"), None)
    env_schema = next((m for m in members if m.kind == "environment_schema"), None)
    return Package(
        root=Path("."),
        members=members,
        ulm_files=ulm,
        uio_files=uio,
        uim_files=uim,
        presentation=presentation,
        environment_schema=env_schema,
    )


def verify_directory_legacy(root_path, **kwargs) -> list[Diagnostic]:
    """Deprecated JSON index verify — retained for internal migration only."""
    return verify_package(root_path, **kwargs)
