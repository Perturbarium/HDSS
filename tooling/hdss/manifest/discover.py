from __future__ import annotations

from pathlib import Path

from hdss.diagnostics import Diagnostic, Severity
from hdss.manifest.package import MemberFile, Package

FORBIDDEN_REL_PATHS = {
    "target.yaml",
    "environment.sealed.yaml",
    "environment.yaml",
}

FORBIDDEN_SUFFIXES = (
    ".example",
)


def _is_forbidden(rel: str) -> bool:
    norm = rel.replace("\\", "/")
    name = Path(norm).name
    if name in FORBIDDEN_REL_PATHS:
        return True
    if any(name.endswith(s) for s in FORBIDDEN_SUFFIXES):
        return False
    return False


def discover_package(root: Path) -> tuple[Package | None, list[Diagnostic]]:
    diagnostics: list[Diagnostic] = []
    root = root.resolve()

    if not root.is_dir():
        return None, [
            Diagnostic(
                code="AIO005",
                severity=Severity.ERROR,
                message=f"Package path is not a directory: {root}",
            )
        ]

    members: list[MemberFile] = []

    for pattern, subset, kind in (
        ("logic/*.ulm", "ulm", None),
        ("io/*.uio", "uio", None),
        ("interface/*.uim", "uim", None),
    ):
        for path in sorted(root.glob(pattern)):
            rel = str(path.relative_to(root)).replace("\\", "/")
            if _is_forbidden(rel):
                continue
            members.append(
                MemberFile(
                    path=path,
                    rel_path=rel,
                    subset=subset,
                    data=path.read_bytes(),
                )
            )

    for rel_name, kind in (
        ("presentation.yaml", "presentation"),
        ("environment.schema.yaml", "environment_schema"),
    ):
        path = root / rel_name
        if path.is_file():
            rel = rel_name
            members.append(
                MemberFile(
                    path=path,
                    rel_path=rel,
                    subset="manifest",
                    kind=kind,
                    data=path.read_bytes(),
                )
            )

    for path in root.rglob("*"):
        if not path.is_file():
            continue
        rel = str(path.relative_to(root)).replace("\\", "/")
        name = path.name
        if name in FORBIDDEN_REL_PATHS and path.read_bytes().strip():
            diagnostics.append(
                Diagnostic(
                    code="AIO004",
                    severity=Severity.ERROR,
                    message=f"Forbidden member in agnostic bundle: {rel}",
                    path=rel,
                )
            )

    ulm = [m for m in members if m.subset == "ulm"]
    uio = [m for m in members if m.subset == "uio"]
    uim = [m for m in members if m.subset == "uim"]
    presentation = next((m for m in members if m.kind == "presentation"), None)
    env_schema = next((m for m in members if m.kind == "environment_schema"), None)

    pkg = Package(
        root=root,
        members=members,
        ulm_files=ulm,
        uio_files=uio,
        uim_files=uim,
        presentation=presentation,
        environment_schema=env_schema,
    )
    return pkg, diagnostics
