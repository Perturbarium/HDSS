from __future__ import annotations

import json
from pathlib import Path

from typer.testing import CliRunner

from hdss.cli import app
from hdss.diagnostics import Diagnostic, Severity, _location, render_diagnostics
from hdss.lint.uim import lint_uim, parse_uim_file
from hdss.lint.uio import lint_uio, parse_uio_file
from hdss.lint.ulm import lint_ulm, parse_ulm_file
from hdss.manifest.package import MemberFile
from hdss.manifest.yaml_manifest import lint_presentation
from hdss.minify.restore import unminify_aio
from hdss.parse.common import ParseError, SourceSpan
from hdss.parse.uim.parse import UimFile, UimRegion, UimSlot, UimSurface
from hdss.parse.uio.parse import UioFile, UioFrame
from hdss.parse.ulm.parse import UlmFile
from hdss.symbols.registry import PackageIndex


def test_diagnostics_render_and_location():
    d = Diagnostic(
        code="E001",
        severity=Severity.WARNING,
        message="heads up",
        path="a.ulm",
        line=3,
        col=7,
        hint="fix it",
    )
    assert _location(d) == "a.ulm:3:7"
    assert _location(Diagnostic(code="E002", severity=Severity.ERROR, message="x")) == ""
    assert d.to_dict()["hint"] == "fix it"

    assert render_diagnostics([], fmt="text") == ""
    text_out = render_diagnostics([d], fmt="text")
    assert "E001" in text_out
    assert "hint: fix it" in text_out

    json_out = json.loads(render_diagnostics([d], fmt="json"))
    assert json_out[0]["code"] == "E001"


def test_parse_error_str_variants():
    assert str(ParseError("boom")) == "boom"
    assert str(ParseError("boom", path="x.ulm")) == "x.ulm: boom"
    assert str(ParseError("boom", path="x.ulm", line=12)) == "x.ulm:12: boom"


def test_lint_ulm_error_codes():
    from hdss.parse.common import SourceSpan

    span = SourceSpan(1, 1)
    assert any(d.code == "ULM001" for d in lint_ulm(UlmFile(domain="", span=span)))
    assert any(d.code == "ULM002" for d in lint_ulm(UlmFile(domain="D", span=span)))

    diags_ops = lint_ulm(
        UlmFile(domain="D", span=span, source="::0x01\n&slot\n")
    )
    assert any(d.code == "ULM003" and "::" in d.message for d in diags_ops)

    diags_amp = lint_ulm(UlmFile(domain="D", span=span, source="&slot\n"))
    assert any(d.code == "ULM003" and "&" in d.message for d in diags_amp)

    ulm, parse_diags = parse_ulm_file("not valid ulm", "bad.ulm")
    assert ulm is None
    assert any(d.code == "ULM000" for d in parse_diags)


def test_lint_uio_error_codes():
    span = SourceSpan(1, 1)
    empty_ns = UioFile(io_namespace="", span=span)
    assert any(d.code == "UIO001" for d in lint_uio(empty_ns))

    dup_and_num = UioFile(
        io_namespace="Pipe",
        span=span,
        frames=[
            UioFrame(
                frame_id="::foo_1",
                schema_name="",
                fields=[{"name": "a", "type": "int"}, {"name": "a", "type": "int"}],
                overload_extensions=[[{"name": "a", "type": "int"}], []],
            ),
            UioFrame(frame_id="::foo_1", schema_name="S"),
        ],
    )
    codes = {d.code for d in lint_uio(dup_and_num)}
    assert {"UIO002", "UIO003", "UIO006", "UIO007", "UIO008"} <= codes

    uio, parse_diags = parse_uio_file("@@@ invalid", "bad.uio")
    assert uio is None
    assert any(d.code == "UIO000" for d in parse_diags)


def test_lint_uim_error_codes():
    surface = UimSurface(
        name="",
        span=SourceSpan(1, 1),
        regions=[
            UimRegion(
                name="R",
                primitive="",
                primitive_args=[],
                children=[
                    UimSlot(name="s", affordance={"role": "PrimaryAction", "props": []}),
                    UimSlot(name="s"),
                ],
            ),
            UimRegion(name="R", primitive="Stack", primitive_args=[], children=[]),
        ],
    )
    codes = {d.code for d in lint_uim(UimFile(surface=surface))}
    assert {"UIM001", "UIM002", "UIM003", "UIM004", "UIM005"} <= codes

    uim, parse_diags = parse_uim_file("not valid uim", "bad.uim")
    assert uim is None
    assert any(d.code == "UIM000" for d in parse_diags)


def test_lint_presentation_variants():
    bad_yaml = MemberFile(
        path=Path("presentation.yaml"),
        rel_path="presentation.yaml",
        subset="presentation",
        data=b":\n  - [unclosed",
    )
    assert any(d.code == "MAN001" for d in lint_presentation(bad_yaml, set()))

    missing_root = MemberFile(
        path=Path("presentation.yaml"),
        rel_path="presentation.yaml",
        subset="presentation",
        data=b"tokens:\n  accent: '#000'\n",
    )
    assert any(d.code == "MAN001" for d in lint_presentation(missing_root, set()))

    valid = MemberFile(
        path=Path("presentation.yaml"),
        rel_path="presentation.yaml",
        subset="presentation",
        data=(
            b"presentation_tokens:\n"
            b"  brand:\n"
            b"    primary: '#fff'\n"
            b"    alias: '$derived-tok'\n"
            b"  list_toks:\n"
            b"    - '$listed-tok'\n"
        ),
    )
    diags = lint_presentation(
        valid,
        {"brand-primary", "derived-tok", "listed-tok", "accent", "spacing-4", "nope"},
    )
    assert [d.code for d in diags] == ["MAN002"]
    assert "nope" in diags[0].message


def test_package_index_ref_helpers():
    idx = PackageIndex()
    assert idx.client_event_ref("Go") == "[ClientEvent:Go]"
    assert idx.server_event_ref("In") == "[ServerEvent:In]"
    assert idx.event_ref("Ev") == "[Event:Ev]"
    assert idx.payload_ref("Msg") == "[Payload:Msg]"
    assert idx.entity_ref("Status", "Ok") == "<Status:Ok>"


def test_unminify_error_paths(tmp_path: Path):
    fake_aio = tmp_path / "x.min.aio"
    fake_aio.write_text("bad", encoding="utf-8")

    missing_map = unminify_aio(fake_aio, map_path=tmp_path / "missing.map")
    assert any(d.code == "MIN002" for d in missing_map)

    empty_map = tmp_path / "empty.map"
    empty_map.write_text("format: hdss-map-v1\n", encoding="utf-8")
    bad_load = unminify_aio(fake_aio, map_path=empty_map)
    assert any(d.code == "MIN002" for d in bad_load)


def test_cli_pack_unminify_unpack_and_preview(fixture_path: Path, tmp_path: Path):
    runner = CliRunner()
    prefix = tmp_path / "pkg"

    res_pack = runner.invoke(app, ["pack", str(fixture_path), "-o", str(prefix)])
    assert res_pack.exit_code == 0, res_pack.output

    min_aio = tmp_path / "pkg.min.aio"
    map_file = tmp_path / "pkg.map"
    unpacked = tmp_path / "unpacked"

    res_unpack = runner.invoke(
        app, ["unpack", str(min_aio), "--map", str(map_file), "-o", str(unpacked)]
    )
    assert res_unpack.exit_code == 0, res_unpack.output

    restored = tmp_path / "restored.aio"
    res_unmin = runner.invoke(
        app, ["unminify", str(min_aio), "--map", str(map_file), "-o", str(restored)]
    )
    assert res_unmin.exit_code == 0, res_unmin.output
    assert restored.is_file()
    from hdss.bundle.aio_container import load_aio

    src_manifest = load_aio(tmp_path / "pkg.aio").manifest_record()
    res_manifest = load_aio(restored).manifest_record()
    assert src_manifest is not None and res_manifest is not None
    assert res_manifest.grammar == src_manifest.grammar

    preview_dir = tmp_path / "preview"
    res_prev = runner.invoke(
        app, ["preview", str(fixture_path), "--out-dir", str(preview_dir)]
    )
    assert res_prev.exit_code == 0, res_prev.output
    assert (preview_dir / "index.html").is_file()
