from __future__ import annotations

from pathlib import Path

from hdss.manifest.package import MemberFile, Package
from hdss.minify.dict_codec import (
    build_shared_dictionary,
    parse_bc2,
    serialize_bc2,
    serialize_bytecode_file,
)
from hdss.preview.contracts import extract_event_contracts
from hdss.preview.tokens import presentation_to_css_vars


def test_bc2_roundtrip_and_smaller_than_json():
    texts = [
        "<Domain:App>\n[ClientEvent:Go] -> {\n  ? .a != \"\"\n} => {\n  ! <Service:Store>.Save(.a)\n}\n",
        "<IO:Pipe>\n@Channel(type: network)\n@Transport(encoding: $Proto, security: mTLS)\n::ping $Ping { id: string }\n",
    ] * 4
    dictionary, payloads = build_shared_dictionary(texts)
    json_wire = serialize_bytecode_file(dictionary, payloads)
    bc2_wire = serialize_bc2(dictionary, payloads)

    assert len(bc2_wire) < len(json_wire)

    dec_dict, dec_payloads = parse_bc2(bc2_wire)
    assert len(dec_payloads) == len(payloads)
    for orig, dec in zip(payloads, dec_payloads):
        assert "".join(dictionary[i] for i in orig) == "".join(dec_dict[i] for i in dec)


def test_presentation_surface_defaults_inheritance():
    data = {
        "presentation_tokens": {
            "surface_defaults": {"background": "$surface-primary", "max_width": "85%"},
            "surfaces": {"A": {}, "B": {"max_width": "60%"}},
        }
    }
    css_a = presentation_to_css_vars(data, surface_name="A")
    css_b = presentation_to_css_vars(data, surface_name="B")
    assert css_a["surface-max-width"] == f"{int(960 * 0.85)}px"
    assert css_b["surface-max-width"] == f"{int(960 * 0.60)}px"


def test_contracts_accept_bare_truthy_guard_shorthand():
    ulm = (
        "<Domain:App>\n"
        "[ClientEvent:Save] -> {\n"
        "    ? .name\n"
        "    ? .email\n"
        "} => {\n"
        "    ! <Service:Db>.Write(.name, .email)\n"
        "}\n"
    )
    pkg = Package(
        root=Path("."),
        ulm_files=[
            MemberFile(
                path=Path("logic/app.ulm"),
                rel_path="logic/app.ulm",
                subset="ulm",
                data=ulm.encode("utf-8"),
            )
        ],
    )
    contracts = extract_event_contracts(pkg)
    guards = contracts["[ClientEvent:Save]"]["guards"]
    assert [g["field"] for g in guards] == ["name", "email"]
    assert all(g["op"] == "!=" and g["value"] == "" for g in guards)
