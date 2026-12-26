from hdss.bundle.record import normalize_body
from hdss.diagnostics import exit_code
from hdss.minify.codec import minify_markup


MARKUP_MEMBERS = (
    ("logic/web_chat.ulm", "ulm"),
    ("io/web_chat.uio", "uio"),
    ("interface/web_chat.uim", "uim"),
    ("interface/web_chat_dm.uim", "uim"),
)


def test_minify_markup_per_subset(fixture_path):
    for rel_path, subset in MARKUP_MEMBERS:
        source = (fixture_path / rel_path).read_text(encoding="utf-8")
        result = minify_markup(normalize_body(source), subset)
        assert result.minified
        assert len(result.minified) < len(source)


def test_minify_unminify_per_subset(fixture_path, tmp_path):
    from hdss.aio.pack import pack_package
    from hdss.aio.paths import min_aio_path, paired_map_path
    from hdss.aio.verify import verify_package
    from hdss.bundle.aio_container import load_aio
    from hdss.minify.restore import unminify_aio

    out = tmp_path / "ga"
    assert exit_code(pack_package(fixture_path, output=out)) == 0
    aio = out.with_suffix(".aio")
    min_aio = min_aio_path(aio)
    map_file = paired_map_path(min_aio)

    from hdss.minify.codec import canonical_unminified_body

    originals = {
        rel_path: canonical_unminified_body(
            (fixture_path / rel_path).read_text(encoding="utf-8"),
            subset,
        )
        for rel_path, subset in MARKUP_MEMBERS
    }

    assert exit_code(verify_package(min_aio, map_path=map_file)) == 0
    assert exit_code(unminify_aio(min_aio, map_path=map_file)) == 0

    container = load_aio(aio)
    for path, original in originals.items():
        record = container.record_by_path(path)
        assert record is not None
        assert record.body == original
        assert record.encoding == "source"
