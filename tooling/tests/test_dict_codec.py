import json

from hdss.minify.dict_codec import (
    build_shared_dictionary,
    decode_indexes,
    dict_compress,
    dict_decompress,
    encode_indexes,
    is_bytecode_two_line_file,
    parse_bytecode_file,
    serialize_bytecode_file,
    tokenize,
)


def test_dictionary_starts_with_newline_and_tab():
    compressed = dict_compress("a\nb\tc")
    dictionary, indexes = compressed.split("\n", 1)
    words = json.loads(dictionary)
    assert words[0] == "\n"
    assert words[1] == "\t"
    assert json.loads(indexes) == [2, 0, 3, 1, 4]


def test_tokenize_keeps_identifiers_atomic():
    assert tokenize("RequestLogin") == ["RequestLogin"]
    assert tokenize("HashPassword") == ["HashPassword"]


def test_roundtrip_preserves_minified_markup():
    sample = "(DOM:WCS)(CEV:RL)->{?.username!=\"\"}"
    assert dict_decompress(dict_compress(sample)) == sample


def test_roundtrip_preserves_multiline_manifest():
    sample = "aio_version: 1\npackage_id: urn:hdss:web-chat@1.0.0\n"
    assert dict_decompress(dict_compress(sample)) == sample


def test_shared_dictionary_deduplicates_across_texts():
    dictionary, index_lists = build_shared_dictionary(
        ["chat room", "group chat", "chat again"]
    )
    assert dictionary.count("chat") == 1
    assert len(dictionary) < 3 + sum(len(tokenize(t)) for t in ["chat room", "group chat", "chat again"])
    assert decode_indexes(dictionary, encode_indexes(index_lists[0])) == "chat room"
    assert decode_indexes(dictionary, encode_indexes(index_lists[2])) == "chat again"


def test_bytecode_two_line_roundtrip():
    dictionary = ["\n", "\t", "chat", "room"]
    payloads = [[2, 3], [2, 4, 3]]
    text = serialize_bytecode_file(dictionary, payloads)
    assert is_bytecode_two_line_file(text)
    loaded_dict, loaded_payloads = parse_bytecode_file(text)
    assert loaded_dict == dictionary
    assert loaded_payloads == payloads


def test_pack_min_aio_obfuscates_before_bytecode(fixture_path, tmp_path):
    from hdss.aio.pack import pack_package
    from hdss.aio.paths import min_aio_path, paired_map_path
    from hdss.bundle.aio_container import load_aio
    from hdss.diagnostics import exit_code
    from hdss.minify.dict_codec import decode_indexes
    from hdss.minify.map_text import load_map
    from hdss.minify.obfuscate import is_opaque_char

    out = tmp_path / "web_chat"
    assert exit_code(pack_package(fixture_path, output=out)) == 0
    min_path = min_aio_path(out.with_suffix(".aio"))
    packed = load_aio(min_path)
    hdss_map = load_map(paired_map_path(min_path))

    ulm_record = next(r for r in packed.member_records() if r.subset == "ulm")
    ulm_packed = decode_indexes(packed.bytecode_dictionary, ulm_record.body)
    assert "(CEV:" not in ulm_packed
    assert "WebChat" not in ulm_packed
    assert "RequestLogin" not in ulm_packed
    assert any(is_opaque_char(ch) for ch in ulm_packed)

    dict_text = min_path.read_text(encoding="utf-8").splitlines()[0]
    assert "WebChat" not in dict_text
    assert "ClientEvent" not in dict_text
    assert "(CEV" not in dict_text

    originals = {sym.original for sym in hdss_map.symbols}
    assert "[ClientEvent:RequestLogin]" in originals
    assert "logic/web_chat.ulm" in {sym.original for sym in hdss_map.symbols}


def test_pack_min_aio_uses_file_dictionary(fixture_path, tmp_path):
    from hdss.aio.pack import pack_package
    from hdss.aio.paths import min_aio_path
    from hdss.bundle.aio_container import load_aio
    from hdss.diagnostics import exit_code

    out = tmp_path / "web_chat"
    assert exit_code(pack_package(fixture_path, output=out)) == 0
    min_path = min_aio_path(out.with_suffix(".aio"))
    text = min_path.read_text(encoding="utf-8")
    assert is_bytecode_two_line_file(text)
    assert "<<D>>" not in text
    assert "<<R>>" not in text
    assert "path:" not in text

    container = load_aio(min_path)
    assert container.bytecode_dictionary is not None
    assert container.bytecode_dictionary[0] == "\n"
    assert container.bytecode_dictionary[1] == "\t"
    dict_line = text.splitlines()[0]
    assert "WebChat" not in dict_line
    assert "ClientEvent" not in dict_line

    ulm = next(r for r in container.member_records() if r.subset == "ulm")
    assert ulm.encoding == "bytecode"
    assert ulm.body.startswith("[")
    assert "\n" not in ulm.body
