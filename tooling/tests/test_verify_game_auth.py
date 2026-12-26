from pathlib import Path

from hdss.diagnostics import exit_code


def test_verify_game_auth_aio_passes(fixture_path, tmp_path):
    from hdss.aio.pack import pack_package
    from hdss.aio.paths import min_aio_path, paired_map_path
    from hdss.aio.verify import verify_package

    out = tmp_path / "web_chat"
    assert exit_code(pack_package(fixture_path, output=out)) == 0
    aio_path = out.with_suffix(".aio")
    min_path = min_aio_path(aio_path)
    map_path = paired_map_path(min_path)
    assert exit_code(verify_package(aio_path)) == 0
    diagnostics = verify_package(min_path, map_path=map_path)
    assert exit_code(diagnostics) == 0, diagnostics


def test_verify_member_digest_mismatch(fixture_path, tmp_path):
    from hdss.aio.pack import pack_package
    from hdss.aio.verify import verify_package
    from hdss.bundle.aio_container import load_aio, save_aio
    from hdss.diagnostics import Severity

    from hdss.aio.paths import min_aio_path, paired_map_path
    from hdss.bundle.wire import WIRE_MINIFIED

    out = tmp_path / "ga"
    pack_package(fixture_path, output=out)
    aio_path = min_aio_path(out.with_suffix(".aio"))
    map_path = paired_map_path(aio_path)
    from hdss.bundle.record import serialize_records

    container = load_aio(aio_path)
    record = next(r for r in container.member_records() if r.subset == "ulm")
    record.digest = "sha256:" + "0" * 64
    aio_path.write_text(serialize_records(container.records, wire=WIRE_MINIFIED), encoding="utf-8")
    diagnostics = verify_package(aio_path, map_path=map_path)
    assert any(d.code == "AIO008" and d.severity == Severity.ERROR for d in diagnostics)


def test_verify_root_digest_mismatch(fixture_path, tmp_path):
    from hdss.aio.pack import pack_package
    from hdss.aio.verify import verify_package
    from hdss.bundle.aio_container import load_aio, save_aio
    from hdss.bundle.manifest_text import parse_manifest, emit_manifest
    from hdss.diagnostics import Severity

    from hdss.aio.paths import min_aio_path, paired_map_path
    from hdss.bundle.wire import WIRE_MINIFIED

    out = tmp_path / "ga"
    pack_package(fixture_path, output=out)
    aio_path = min_aio_path(out.with_suffix(".aio"))
    map_path = paired_map_path(aio_path)
    from hdss.bundle.manifest_text import emit_manifest
    from hdss.bundle.record import serialize_records

    container = load_aio(aio_path)
    manifest_rec = container.manifest_record()
    assert manifest_rec is not None
    manifest = parse_manifest(manifest_rec.body)
    manifest.root_digest = "sha256:deadbeef"
    manifest_rec.body = emit_manifest(manifest)
    aio_path.write_text(serialize_records(container.records, wire=WIRE_MINIFIED), encoding="utf-8")
    diagnostics = verify_package(aio_path, map_path=map_path)
    assert any(d.code == "AIO002" and d.severity == Severity.ERROR for d in diagnostics)


def test_parse_uim_web_chat(fixture_path):
    from hdss.parse.uim.parse import parse_uim

    source = (fixture_path / "interface" / "web_chat.uim").read_text()
    uim = parse_uim(source)
    assert uim.surface.name == "WebChatLogin"
    assert uim.surface.regions


def test_parse_uio_web_chat(fixture_path):
    from hdss.parse.uio.parse import parse_uio

    source = (fixture_path / "io" / "web_chat.uio").read_text()
    uio = parse_uio(source)
    assert uio.io_namespace == "WebChatPipe"
    assert len(uio.frames) >= 2


def test_parse_ulm_web_chat(fixture_path):
    from hdss.parse.ulm.parse import parse_ulm

    source = (fixture_path / "logic" / "web_chat.ulm").read_text()
    ulm = parse_ulm(source)
    assert ulm.domain == "WebChatSystem"
    assert "RequestLogin" in {e.name for e in ulm.events if e.kind == "ClientEvent"}


def test_lint_web_chat_clean(fixture_path):
    from hdss.diagnostics import exit_code
    from hdss.lint.runner import lint_package

    diagnostics = lint_package(fixture_path, check_anchors=True)
    errors = [d for d in diagnostics if d.severity.value == "error"]
    assert exit_code(diagnostics) == 0, errors


def test_preview_html_smoke(fixture_path):
    from hdss.preview.server import render_preview_html

    uim = (fixture_path / "interface" / "web_chat.uim").read_text()
    pres = (fixture_path / "presentation.yaml").read_text()
    html = render_preview_html(
        uim,
        pres,
        state={"auth_status": "Success"},
        href_map={
            "WebChatLogin": "WebChatLogin.html",
            "WebChatMessenger": "WebChatMessenger.html",
        },
    )
    assert "username" in html or "Sign In" in html
    assert "WebChatLogin" in html
    assert "data-guard=" in html
    assert "state-picker" in html
    assert "applyGuardState" in html
    assert "WebChatMessenger.html" in html
    assert "el.dataset.guard === value" in html or "dataset.guard === value" in html


def test_preview_hidden_hides_guarded_slots(fixture_path):
    from hdss.preview.server import render_preview_html

    uim = (fixture_path / "interface" / "web_chat.uim").read_text()
    pres = (fixture_path / "presentation.yaml").read_text()
    html = render_preview_html(uim, pres, state={})
    assert 'style="display:none"' in html
    assert "(hidden)" in html


def test_preview_bundle_writes_per_surface(fixture_path, tmp_path):
    from hdss.manifest.discover import discover_package
    from hdss.preview.server import write_preview_bundle

    package, _ = discover_package(fixture_path)
    out_dir = tmp_path / "preview"
    written = write_preview_bundle(package, out_dir)
    names = {path.name for path in written}
    assert "index.html" in names
    assert "WebChatLogin.html" in names
    assert "WebChatMessenger.html" in names
    assert "WebChatDM.html" in names
    assert "WebChatGroupChat.html" in names
    assert "WebChatAddFriend.html" in names
    assert "WebChatNewGroup.html" in names
    login = (out_dir / "WebChatLogin.html").read_text()
    messenger = (out_dir / "WebChatMessenger.html").read_text()
    dm = (out_dir / "WebChatDM.html").read_text()
    assert "WebChatMessenger.html" in login
    assert "WebChatDM.html" in messenger
    assert "WebChatMessenger.html" in dm


def test_pack_roundtrip(fixture_path, tmp_path):
    from hdss.aio.pack import pack_package
    from hdss.aio.verify import verify_package
    from hdss.lint.runner import lint_package

    from hdss.aio.paths import min_aio_path, paired_map_path

    out = tmp_path / "ga"
    assert exit_code(pack_package(fixture_path, output=out)) == 0
    aio = min_aio_path(out.with_suffix(".aio"))
    assert exit_code(verify_package(aio, map_path=paired_map_path(aio))) == 0
    assert exit_code(lint_package(fixture_path, check_anchors=True)) == 0


def test_anchor_unresolved(fixture_path, tmp_path):
    from hdss.aio.pack import pack_package
    from hdss.aio.verify import verify_package
    from hdss.bundle.aio_container import load_aio, save_aio
    from hdss.bundle.manifest_text import parse_manifest
    from hdss.diagnostics import Severity

    from hdss.aio.paths import min_aio_path, paired_map_path

    out = tmp_path / "ga"
    pack_package(fixture_path, output=out)
    aio_path = min_aio_path(out.with_suffix(".aio"))
    map_path = paired_map_path(aio_path)
    from hdss.bundle.manifest_text import emit_manifest
    from hdss.minify.dict_codec import encode_text_with_dictionary

    container = load_aio(aio_path)
    manifest_rec = container.manifest_record()
    assert manifest_rec is not None
    assert container.bytecode_dictionary is not None
    manifest = container.manifest()
    if manifest.anchors:
        manifest.anchors[0].uim_slots = ["bogus_slot"]
    manifest_rec.body = encode_text_with_dictionary(
        container.bytecode_dictionary,
        emit_manifest(manifest),
    )
    manifest_rec.ensure_digest()
    save_aio(container, aio_path)
    diagnostics = verify_package(aio_path, map_path=map_path, check_anchors=True)
    assert exit_code(diagnostics) == 1
    assert any(d.code == "AIO003" and d.severity == Severity.ERROR for d in diagnostics)


def test_uim_breakpoint_delta_violation():
    from hdss.diagnostics import Severity
    from hdss.lint.uim import lint_uim
    from hdss.parse.uim.parse import parse_uim

    source = """
<Surface:Test>
[Region:Root] > Stack(V) {
    &a %Text(heading) "Hi"
}
@breakpoint(narrow) ~ {
    [Region:Extra] > Stack(V) { &b %Text(heading) "Bad" }
}
"""
    uim = parse_uim(source, path="test.uim")
    diagnostics = lint_uim(uim)
    assert any(d.code == "UIM006" and d.severity == Severity.ERROR for d in diagnostics)


def test_cross_payload_field_parity_violation():
    from hdss.diagnostics import Severity
    from hdss.lint.cross import lint_cross
    from hdss.parse.ulm.symbols import UlmSymbols
    from hdss.parse.uio.symbols import UioSymbols
    from hdss.symbols.registry import PackageIndex

    index = PackageIndex(
        ulm=UlmSymbols(
            domain="Test",
            payload_fields={"LoginRequest": {"TotallyUnknown"}},
        ),
        uio=UioSymbols(
            io_namespace="TestPipe",
            schemas={"LoginRequest": [{"name": "username", "type": "string"}]},
        ),
    )
    diagnostics = lint_cross(index)
    assert any(d.code == "XREF008" and d.severity == Severity.ERROR for d in diagnostics)


def test_pack_dry_run(fixture_path):
    from hdss.aio.pack import pack_package
    from hdss.diagnostics import exit_code

    diagnostics = pack_package(fixture_path, dry_run=True)
    assert exit_code(diagnostics) == 0, diagnostics
