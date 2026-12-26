from hdss.aio.digest import member_digest
from hdss.bundle.record import parse_records, serialize_record, AioRecord
from hdss.diagnostics import exit_code


def test_record_roundtrip():
    record = AioRecord(
        path="logic/test.ulm",
        body="<Domain:Test>",
        subset="ulm",
        grammar="ulm/1",
        encoding="source",
    )
    record.ensure_digest()
    text = serialize_record(record)
    parsed = parse_records(text)
    assert len(parsed) == 1
    assert parsed[0].path == "logic/test.ulm"
    assert parsed[0].body == "<Domain:Test>"
    assert parsed[0].digest == record.digest


def test_pack_verify_two_files(fixture_path, tmp_path):
    from hdss.aio.pack import pack_package
    from hdss.aio.paths import min_aio_path, paired_map_path
    from hdss.aio.verify import verify_package

    out = tmp_path / "web_chat"
    diagnostics = pack_package(fixture_path, output=out)
    assert exit_code(diagnostics) == 0, diagnostics
    aio = out.with_suffix(".aio")
    min_aio = min_aio_path(aio)
    map_file = paired_map_path(min_aio)
    assert aio.is_file()
    assert min_aio.is_file()
    assert map_file.is_file()
    assert not (fixture_path / "aio.index.json").exists()
    assert exit_code(verify_package(aio)) == 0
    diagnostics = verify_package(min_aio, map_path=map_file)
    assert exit_code(diagnostics) == 0, diagnostics


def test_minify_unminify_roundtrip(fixture_path, tmp_path):
    from hdss.aio.pack import pack_package
    from hdss.aio.paths import min_aio_path, paired_map_path
    from hdss.aio.verify import verify_package
    from hdss.minify.restore import unminify_aio
    from hdss.bundle.aio_container import load_aio
    from hdss.bundle.record import normalize_body

    out = tmp_path / "ga"
    assert exit_code(pack_package(fixture_path, output=out)) == 0
    aio = out.with_suffix(".aio")
    min_aio = min_aio_path(aio)
    map_file = paired_map_path(min_aio)

    from hdss.minify.codec import canonical_unminified_body

    container_before = load_aio(aio)
    originals = {
        r.path: canonical_unminified_body(r.body, r.subset or "")
        for r in container_before.member_records()
        if r.subset in {"ulm", "uio", "uim"}
    }

    assert exit_code(verify_package(min_aio, map_path=map_file)) == 0
    assert exit_code(unminify_aio(min_aio, map_path=map_file)) == 0
    container_after = load_aio(aio)
    for path, original in originals.items():
        record = container_after.record_by_path(path)
        assert record is not None
        assert record.body == original
        assert record.encoding == "source"


def test_unpack(fixture_path, tmp_path):
    from hdss.aio.pack import pack_package
    from hdss.aio.paths import min_aio_path, paired_map_path
    from hdss.bundle.unpack import unpack_aio

    out = tmp_path / "ga"
    pack_package(fixture_path, output=out)
    min_aio = min_aio_path(out.with_suffix(".aio"))
    dest = tmp_path / "unpacked"
    diagnostics = unpack_aio(min_aio, dest, map_path=paired_map_path(min_aio))
    assert exit_code(diagnostics) == 0
    assert (dest / "logic" / "web_chat.ulm").is_file()
    assert (dest / "interface" / "web_chat_dm.uim").is_file()
