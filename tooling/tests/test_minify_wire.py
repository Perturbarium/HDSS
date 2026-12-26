from hdss.aio.paths import min_aio_path, paired_map_path
from hdss.bundle.constants import MIN_RECORD_START, RECORD_START
from hdss.diagnostics import exit_code


def test_pack_writes_source_and_min_aio(fixture_path, tmp_path):
    from hdss.aio.pack import pack_package

    out = tmp_path / "web_chat"
    assert exit_code(pack_package(fixture_path, output=out)) == 0
    aio_path = out.with_suffix(".aio")
    min_path = min_aio_path(aio_path)
    map_path = paired_map_path(min_path)

    source_text = aio_path.read_text(encoding="utf-8")
    assert RECORD_START in source_text
    assert MIN_RECORD_START not in source_text
    assert "encoding: source" in source_text

    assert min_path.is_file()
    minified_text = min_path.read_text(encoding="utf-8")
    assert MIN_RECORD_START not in minified_text
    assert RECORD_START not in minified_text
    assert "path:" not in minified_text
    assert minified_text.strip().count("\n") == 1

    assert map_path.is_file()
    map_text = map_path.read_text(encoding="utf-8")
    assert map_text.startswith("<<M>>\n")
    assert "<<R>>" in map_text
    assert "<<MS>>" not in map_text
    assert f"aio: {min_path.name}" in map_text


def test_minify_uses_compact_map_delimiters(fixture_path, tmp_path):
    from hdss.aio.pack import pack_package

    out = tmp_path / "web_chat"
    pack_package(fixture_path, output=out)
    map_path = paired_map_path(min_aio_path(out.with_suffix(".aio")))

    map_text = map_path.read_text(encoding="utf-8")
    assert map_text.startswith("<<M>>\n")
    assert "<<R>>" in map_text
    assert "<<MS>>" not in map_text
    assert "minified_digest:" not in map_text
    assert "<<<HDSS/MAP>>>" not in map_text


def test_unminify_restores_source_delimiters(fixture_path, tmp_path):
    from hdss.aio.pack import pack_package
    from hdss.aio.verify import verify_package
    from hdss.minify.restore import unminify_aio

    out = tmp_path / "web_chat"
    pack_package(fixture_path, output=out)
    aio_path = out.with_suffix(".aio")
    min_path = min_aio_path(aio_path)
    map_path = paired_map_path(min_path)

    assert exit_code(unminify_aio(min_path, map_path=map_path)) == 0

    restored = aio_path.read_text(encoding="utf-8")
    assert RECORD_START in restored
    assert MIN_RECORD_START not in restored
    assert exit_code(verify_package(aio_path)) == 0
    assert exit_code(verify_package(min_path, map_path=map_path)) == 0


def test_web_chat_fixture_uses_min_aio(fixture_path):
    from hdss.aio.paths import min_aio_path, paired_map_path

    aio_path = fixture_path / "web_chat.aio"
    min_path = min_aio_path(aio_path)
    map_path = paired_map_path(min_path)
    if not min_path.is_file():
        return
    source_text = aio_path.read_text(encoding="utf-8")
    min_text = min_path.read_text(encoding="utf-8")
    map_text = map_path.read_text(encoding="utf-8")
    assert RECORD_START in source_text
    assert MIN_RECORD_START not in source_text
    assert min_text.strip().count("\n") == 1
    assert min_text.startswith("[")
    assert "<<<HDSS/RECORD>>>" not in min_text
    assert "<<R>>" not in min_text
    assert map_text.startswith("<<M>>\n")
    assert "<<<HDSS/MAP>>>" not in map_text


def test_minify_roundtrip_preserves_source(fixture_path, tmp_path):
    from hdss.aio.pack import pack_package
    from hdss.bundle.aio_container import load_aio
    from hdss.minify.restore import unminify_aio

    out = tmp_path / "web_chat"
    pack_package(fixture_path, output=out)
    aio_path = out.with_suffix(".aio")
    min_path = min_aio_path(aio_path)
    map_path = paired_map_path(min_path)

    from hdss.minify.codec import canonical_unminified_body

    before = load_aio(aio_path)
    expected_bodies = {
        r.path: canonical_unminified_body(r.body, r.subset or "")
        for r in before.member_records()
        if r.subset in {"ulm", "uio", "uim"}
    }

    unminify_aio(min_path, map_path=map_path)

    after = load_aio(aio_path)
    after_bodies = {
        r.path: r.body
        for r in after.member_records()
        if r.subset in {"ulm", "uio", "uim"}
    }
    assert after_bodies == expected_bodies
