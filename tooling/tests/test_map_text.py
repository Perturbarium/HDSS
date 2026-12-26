import re

from hdss.diagnostics import Severity, exit_code
from hdss.minify.map_text import HdssMap, emit_stub_map, load_map, parse_map, save_map, serialize_map


def test_stub_map_roundtrip(tmp_path):
    text = emit_stub_map("urn:hdss:test@1.0.0", "test.aio", "sha256:abc")
    parsed = parse_map(text)
    assert parsed.package_id == "urn:hdss:test@1.0.0"
    assert parsed.aio == "test.aio"
    assert parsed.aio_digest == "sha256:abc"
    assert parsed.records == []
    assert parsed.sources == []


def test_map_replacement_table_roundtrip(tmp_path):
    from hdss.minify.map_text import MapSymbolEntry

    hdss_map = HdssMap(
        package_id="urn:hdss:test@1",
        aio="t.min.aio",
        aio_digest="sha256:dead",
    )
    hdss_map.symbols.append(MapSymbolEntry(path="", subset="", token="\ue000", original="chat"))
    from hdss.bundle.wire import WIRE_MINIFIED

    path = tmp_path / "t.map"
    path.write_text(serialize_map(hdss_map, wire=WIRE_MINIFIED), encoding="utf-8")
    loaded = load_map(path)
    assert len(loaded.symbols) == 1
    assert loaded.symbols[0].original == "chat"
    assert "<<MS>>" not in path.read_text(encoding="utf-8")


def test_aio_digest_mismatch_emits_aio010(fixture_path, tmp_path):
    from hdss.aio.pack import pack_package
    from hdss.aio.paths import min_aio_path, paired_map_path
    from hdss.aio.verify import verify_package

    out = tmp_path / "ga"
    assert exit_code(pack_package(fixture_path, output=out)) == 0
    aio = min_aio_path(out.with_suffix(".aio"))
    map_file = paired_map_path(aio)

    text = map_file.read_text(encoding="utf-8")
    text = re.sub(
        r"^aio_digest: sha256:[a-f0-9]+$",
        "aio_digest: sha256:" + "0" * 64,
        text,
        count=1,
        flags=re.MULTILINE,
    )
    map_file.write_text(text, encoding="utf-8")

    diagnostics = verify_package(aio, map_path=map_file)
    assert any(d.code == "AIO010" and d.severity == Severity.ERROR for d in diagnostics)
