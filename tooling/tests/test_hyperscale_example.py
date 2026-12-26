from __future__ import annotations

from pathlib import Path

from hdss.aio.verify import verify_package
from hdss.diagnostics import Severity, exit_code
from hdss.lint.runner import lint_package
from hdss.manifest.discover import discover_package
from hdss.preview.surfaces import discover_preview_surfaces
from hdss.preview.server import write_preview_bundle


HYPERSCALE_ROOT = Path(__file__).resolve().parents[2] / "examples" / "hyperscale-infra"


def test_hyperscale_lint_strict_clean():
    diags = lint_package(HYPERSCALE_ROOT, strict=True)
    assert exit_code(diags) == 0, diags
    assert not [d for d in diags if d.severity == Severity.ERROR]


def test_hyperscale_aio_and_min_aio_verify():
    assert exit_code(verify_package(HYPERSCALE_ROOT / "hyperscale_infra.aio")) == 0
    assert (
        exit_code(
            verify_package(
                HYPERSCALE_ROOT / "hyperscale_infra.min.aio",
                map_path=HYPERSCALE_ROOT / "hyperscale_infra.map",
            )
        )
        == 0
    )


def test_hyperscale_has_12_surfaces_and_renders_bundle(tmp_path: Path):
    package, diags = discover_package(HYPERSCALE_ROOT)
    assert package is not None
    assert exit_code(diags) == 0
    assert len(package.ulm_files) == 12
    assert len(package.uio_files) == 12
    assert len(package.uim_files) == 12

    surfaces = discover_preview_surfaces(package)
    assert len(surfaces) == 12
    assert all(s.uim_source for s in surfaces)

    written = write_preview_bundle(package, tmp_path)
    assert len(written) == 13  # 12 surfaces + index.html
    assert (tmp_path / "index.html").is_file()
    assert (tmp_path / "FleetOverview.html").is_file()
