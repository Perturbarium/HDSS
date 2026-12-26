from __future__ import annotations

from pathlib import Path
from typing import Optional

import typer

from hdss.diagnostics import exit_code, render_diagnostics

app = typer.Typer(
    name="hdss",
    help="HDSS manifest lint, AIO pack/verify/minify, and UIM preview.",
    no_args_is_help=True,
)


def _run_and_exit(diagnostics, fmt: str = "text") -> None:
    output = render_diagnostics(diagnostics, fmt=fmt)
    if output:
        typer.echo(output)
    raise typer.Exit(exit_code(diagnostics))


@app.command()
def verify(
    path: Path = typer.Argument(..., help="AIO .aio file or manifest directory"),
    map: Optional[Path] = typer.Option(None, "--map", help="Paired .map file"),
    strict: bool = typer.Option(False, help="Warn on untracked members"),
    check_anchors: bool = typer.Option(False, help="Validate anchor table entries"),
    format: str = typer.Option("text", "--format", help="text or json"),
) -> None:
    """Verify .aio record digests and optional .map coupling."""
    from hdss.aio.verify import verify_package

    diagnostics = verify_package(
        path,
        strict=strict,
        check_anchors=check_anchors,
        map_path=map,
    )
    _run_and_exit(diagnostics, fmt=format)


@app.command()
def lint(
    path: Path = typer.Argument(..., help="HDSS manifest directory"),
    format: str = typer.Option("text", "--format", help="text or json"),
    check_anchors: bool = typer.Option(True, help="Validate anchor table entries"),
    strict: bool = typer.Option(
        False,
        help="Promote proven ULM circuit findings (ULM010–ULM014) to errors",
    ),
) -> None:
    """Lint ULM, UIO, UIM, and cross-markup anchors."""
    from hdss.lint.runner import lint_package

    diagnostics = lint_package(path, check_anchors=check_anchors, strict=strict)
    _run_and_exit(diagnostics, fmt=format)


@app.command()
def pack(
    path: Path = typer.Argument(..., help="HDSS manifest directory"),
    output: Optional[Path] = typer.Option(None, "-o", "--output", help="Output basename prefix"),
    package_id: Optional[str] = typer.Option(None, "--id", help="URN package id"),
    dry_run: bool = typer.Option(False, help="Validate only; do not write files"),
) -> None:
    """Pack manifest into BASENAME.aio + BASENAME.min.aio + BASENAME.map."""
    from hdss.aio.pack import pack_package

    diagnostics = pack_package(
        path,
        output=output,
        package_id=package_id,
        dry_run=dry_run,
    )
    _run_and_exit(diagnostics)


@app.command(hidden=True)
def minify(
    path: Path = typer.Argument(..., help="Source PKG.aio file"),
    map: Optional[Path] = typer.Option(None, "--map", help="Paired .map file"),
    check: bool = typer.Option(False, "--check", help="Round-trip check without writing"),
    format: str = typer.Option("text", "--format", help="text or json"),
) -> None:
    """Deprecated — minification runs automatically during hdss pack."""
    from hdss.aio.paths import min_aio_path, paired_map_path
    from hdss.minify.minify import minify_aio

    output = min_aio_path(path)
    diagnostics = minify_aio(
        path,
        output_aio=output,
        map_path=map or paired_map_path(output),
        check=check,
    )
    _run_and_exit(diagnostics, fmt=format)


@app.command(name="unminify")
def unminify_cmd(
    path: Path = typer.Argument(..., help="PKG.aio file"),
    map: Optional[Path] = typer.Option(None, "--map", help="Paired .map file"),
    output: Optional[Path] = typer.Option(None, "-o", "--output", help="Output .aio path"),
    format: str = typer.Option("text", "--format", help="text or json"),
) -> None:
    """Restore source markup and source wire in .aio from .map."""
    from hdss.minify.restore import unminify_aio

    diagnostics = unminify_aio(path, map_path=map, output=output)
    _run_and_exit(diagnostics, fmt=format)


@app.command()
def unpack(
    path: Path = typer.Argument(..., help="PKG.aio file"),
    output: Path = typer.Option(..., "-o", "--output", help="Output directory"),
    map: Optional[Path] = typer.Option(None, "--map", help="Paired .map file"),
    format: str = typer.Option("text", "--format", help="text or json"),
) -> None:
    """Extract .aio members to a directory."""
    from hdss.bundle.unpack import unpack_aio

    diagnostics = unpack_aio(path, output, map_path=map)
    _run_and_exit(diagnostics, fmt=format)


@app.command()
def preview(
    path: Path = typer.Argument(..., help="HDSS manifest directory"),
    surface: Optional[str] = typer.Option(None, help="Surface name to preview"),
    state: Optional[Path] = typer.Option(None, "--state", help="Mock ULM state JSON"),
    port: int = typer.Option(8765, help="HTTP server port"),
    out: Optional[Path] = typer.Option(None, "--out", help="Write static HTML file or directory"),
    out_dir: Optional[Path] = typer.Option(
        None,
        "--out-dir",
        help="Write one HTML file per surface plus index.html",
    ),
    open_browser: bool = typer.Option(False, "--open", help="Open browser"),
) -> None:
    """Preview UIM topology with presentation tokens."""
    from hdss.preview.server import run_preview

    code = run_preview(
        path,
        surface=surface,
        state_path=state,
        port=port,
        out_path=out,
        out_dir=out_dir,
        open_browser=open_browser,
    )
    raise typer.Exit(code)


def main() -> None:
    app()


if __name__ == "__main__":
    main()
