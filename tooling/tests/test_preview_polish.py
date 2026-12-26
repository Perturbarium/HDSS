from __future__ import annotations

from hdss.preview.render import extract_guard_states
from hdss.parse.uim.parse import parse_uim
from hdss.preview.server import render_preview_html, render_preview_index
from hdss.preview.surfaces import PreviewSurface


def test_preview_renders_destructive_password_and_escapes_html():
    uim = """
<Surface:DangerPanel>
[Region:Root] > Stack(V, center) {
    &pw   !Field(bind: <Domain:App>.pw, mask: true, label: "Secret <Key>")
    &nuke !DestructiveAction(on: [ClientEvent:DeleteAll]) "Delete <All>"
    ? .auth == <Auth:Denied> => &err %Alert(danger) "Denied <b>now</b>"
    ? .mode == <Mode:ReadOnly> => &ro %Alert(info) "Read only"
}
"""
    pres = """
presentation_tokens:
  surfaces:
    DangerPanel:
      max_width: "60%"
"""
    html = render_preview_html(uim, pres)

    assert 'type="password"' in html
    assert "Secret &lt;Key&gt;" in html
    assert "Secret <Key>" not in html
    assert 'class="destructive-action"' in html
    assert 'data-event="[ClientEvent:DeleteAll]"' in html
    assert "Delete &lt;All&gt;" in html
    assert "Denied &lt;b&gt;now&lt;/b&gt;" in html
    assert 'data-guard-field="auth"' in html
    assert 'data-guard-field="mode"' in html
    assert 'id="viewport-toggle"' in html
    assert 'id="event-toast"' in html
    assert 'class="alert alert-info"' in html


def test_extract_guard_states_multiple_fields():
    uim = parse_uim(
        """
<Surface:Multi>
[Region:Root] > Stack(V) {
    ? .a == <A:One> => &x %Alert(success) "1"
    ? .a == <A:Two> => &y %Alert(warning) "2"
    ? .b == <B:Err> => &z %Alert(danger) "3"
}
"""
    )
    specs = extract_guard_states(uim)
    assert [(s.field, s.entities) for s in specs] == [
        ("a", ["One", "Two"]),
        ("b", ["Err"]),
    ]


def test_preview_index_pluralization_and_grid():
    surfaces = [
        PreviewSurface(
            name="One",
            uim_source="<Surface:One>",
            uim_rel_path="interface/one.uim",
            html_name="One.html",
        ),
        PreviewSurface(
            name="Two",
            uim_source="",
            uim_rel_path="",
            html_name="Two.html",
        ),
    ]
    out = render_preview_index(surfaces, "presentation_tokens: {}")
    assert "2 surfaces" in out
    assert "surface-grid" in out
    assert "One.html" in out
    assert "without matching interface/*.uim" in out


def test_extract_event_contracts_from_hyperscale():
    from pathlib import Path
    from hdss.manifest.discover import discover_package
    from hdss.preview.contracts import extract_event_contracts
    from hdss.preview.server import write_preview_bundle

    root = Path(__file__).resolve().parents[2] / "examples" / "hyperscale-infra"
    pkg, _ = discover_package(root)
    assert pkg is not None

    contracts = extract_event_contracts(pkg)
    drain = contracts["[ClientEvent:RequestRegionalDrain]"]
    assert drain["domain"] == "GlobalEdge"
    assert [g["field"] for g in drain["guards"]] == ["region", "reason"]
    assert any("GslbRouter" in s for s in drain["services"])
    assert "RegionDrainCmd" in drain["payloads"]
    assert "::region_drain" in drain["frames"]

    import tempfile

    with tempfile.TemporaryDirectory() as tmp:
        write_preview_bundle(pkg, Path(tmp))
        fleet_html = (Path(tmp) / "FleetOverview.html").read_text(encoding="utf-8")
        assert "eventContracts" in fleet_html
        assert "::region_drain" in fleet_html
        assert "execution trace" in fleet_html
