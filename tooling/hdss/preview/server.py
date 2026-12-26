from __future__ import annotations

import html as html_lib
import json
import webbrowser
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

import yaml
from jinja2 import Environment, FileSystemLoader, select_autoescape

from hdss.manifest.discover import discover_package
from hdss.manifest.package import Package
from hdss.parse.uim.parse import parse_uim
from hdss.preview.contracts import extract_event_contracts
from hdss.preview.render import extract_guard_states, uim_to_ir
from hdss.preview.surfaces import (
    PreviewSurface,
    discover_preview_surfaces,
    outgoing_links,
    surface_href_map,
    surface_html_name,
)
from hdss.preview.tokens import presentation_to_css_vars

TEMPLATES = Path(__file__).resolve().parents[2] / "templates"


def _jinja_env() -> Environment:
    return Environment(
        loader=FileSystemLoader(str(TEMPLATES)),
        autoescape=select_autoescape(["html", "xml"]),
    )


def _esc(value: Any) -> str:
    return html_lib.escape(str(value), quote=True)


def _guard_attrs(node) -> str:
    if not node.guard_value:
        return ""
    style = "" if node.visible else ' style="display:none"'
    field_attr = f' data-guard-field="{_esc(node.guard_field)}"' if node.guard_field else ""
    return f'{field_attr} data-guard="{_esc(node.guard_value)}"{style}'


def _stack_layout_classes(args: list) -> tuple[str, str]:
    """Map UIM Stack(axis, align, justify) args to flex CSS."""
    align = "stretch"
    justify = "stretch"
    for arg in args:
        if isinstance(arg, dict):
            val = str(arg.get("value", arg.get("name", ""))).strip().lower()
        else:
            val = str(arg).strip().lower()
        if val in ("v", "h"):
            continue
        if val in ("center", "stretch", "start", "end"):
            if align == "stretch":
                align = val
            else:
                justify = val
    return align, justify


def _link_href(props: dict, href_map: dict[str, str]) -> str | None:
    import re

    aff = props.get("affordance", {})
    for prop in aff.get("props", []):
        val = prop.get("value")
        if not isinstance(val, str):
            continue
        if "<Surface:" in val:
            match = re.search(r"<Surface:(?P<name>[A-Za-z_][A-Za-z0-9_]*)>", val)
            if match:
                return href_map.get(match.group("name"))
        if prop.get("name") == "target" and val:
            return href_map.get(val.strip())
    return None


def _node_to_html(node, css_class: str = "", *, href_map: dict[str, str] | None = None) -> str:
    href_map = href_map or {}
    kind = node.kind
    props = node.props
    children_html = "".join(
        _node_to_html(c, href_map=href_map) for c in node.children
    )

    if kind == "Surface":
        name = _esc(props.get("name", "Surface"))
        return (
            f'<div class="surface" data-surface="{name}">'
            f"{children_html}</div>"
        )

    if kind in ("Stack", "Cluster", "Grid", "Scroll", "Rail", "Split", "Overlay", "Canvas"):
        axis = "column"
        args = props.get("args", [])
        align, justify = _stack_layout_classes(args)
        for arg in args:
            if isinstance(arg, dict):
                val = arg.get("value", arg.get("name"))
            else:
                val = arg
            if val == "V":
                axis = "column"
            elif val == "H":
                axis = "row"
        cls = f"layout-{kind.lower()}"
        extra = ""
        if kind == "Stack":
            extra = f" align-{align} justify-{justify}"
        style = f"flex-direction:{axis};" if kind in ("Stack", "Cluster") else ""
        return (
            f'<div class="{cls}{extra} region" data-region="{_esc(props.get("region", ""))}" '
            f'style="{style}">{children_html}</div>'
        )

    if kind == "Field":
        label = _prop(props, "label") or node.slot or "Field"
        if isinstance(label, str):
            label = label.strip('"')
        mask_val = _prop(props, "mask")
        is_masked = mask_val is True or str(mask_val).lower() == "true"
        input_type = "password" if is_masked else "text"
        bind = _prop(props, "bind")
        bind_attr = f' data-bind="{_esc(bind)}"' if bind else ""
        placeholder = f' placeholder="{_esc(label)}"' if label else ""
        return (
            f'<label class="field"{_guard_attrs(node)}><span>{_esc(label)}</span>'
            f'<input type="{input_type}" name="{_esc(node.slot or "")}"{placeholder}{bind_attr} /></label>'
        )

    if kind in ("PrimaryAction", "DestructiveAction"):
        text = _esc(node.text or "Action")
        btn_cls = "destructive-action" if kind == "DestructiveAction" else "primary-action"
        on_event = _prop(props, "on")
        event_attr = f' data-event="{_esc(on_event)}"' if on_event else ""
        return f'<button class="{btn_cls}" type="button"{event_attr}{_guard_attrs(node)}>{text}</button>'

    if kind == "Link":
        text = _esc(node.text or "Link")
        href = _link_href(props, href_map)
        if href:
            return f'<a class="surface-link" href="{_esc(href)}"{_guard_attrs(node)}>{text}</a>'
        return f'<span class="surface-link surface-link-missing"{_guard_attrs(node)}>{text}</span>'

    if kind in ("Alert", "Slot"):
        preset = _esc(_presentation_variant(props))
        text = _esc(node.text or node.slot or "")
        pres_type = props.get("presentation", {}).get("type")
        if kind == "Alert" or pres_type == "Alert":
            return f'<div class="alert alert-{preset}" role="status"{_guard_attrs(node)}>{text}</div>'
        if pres_type == "Icon":
            return f'<div class="icon" aria-hidden="true"{_guard_attrs(node)}>{_esc(node.text or "◆")}</div>'
        if pres_type == "Text":
            return f'<div class="text-heading"{_guard_attrs(node)}>{text}</div>'

    text = _esc(node.text or "")
    return f'<div class="slot" data-slot="{_esc(node.slot or "")}"{_guard_attrs(node)}>{text}{children_html}</div>'


def _prop(props: dict, name: str) -> Any:
    aff = props.get("affordance", {})
    for p in aff.get("props", []):
        if p.get("name") == name:
            return p.get("value")
    return None


def _presentation_variant(props: dict) -> str:
    pres = props.get("presentation", {})
    for arg in pres.get("args", []):
        if arg.get("name") is None and isinstance(arg.get("value"), str):
            return arg["value"]
        if arg.get("name") == "danger":
            return "danger"
    args = pres.get("args", [])
    if args:
        val = args[0].get("value") if isinstance(args[0], dict) else args[0]
        if isinstance(val, str):
            return val
    return "info"


def render_preview_html(
    uim_source: str,
    presentation_source: str,
    *,
    surface_name: str | None = None,
    state: dict[str, Any] | None = None,
    surfaces: list[PreviewSurface] | None = None,
    href_map: dict[str, str] | None = None,
    event_contracts: dict[str, dict[str, Any]] | None = None,
) -> str:
    uim = parse_uim(uim_source)
    if surface_name and uim.surface.name != surface_name:
        raise ValueError(f"Surface not found: {surface_name}")

    pres = yaml.safe_load(presentation_source) or {}
    css_vars = presentation_to_css_vars(pres, surface_name=uim.surface.name)
    ir = uim_to_ir(uim, state=state)
    href_map = href_map or {uim.surface.name: surface_html_name(uim.surface.name)}
    body = _node_to_html(ir, href_map=href_map)

    guard_specs = extract_guard_states(uim)
    guard_spec = guard_specs[0] if guard_specs else None
    nav_surfaces = surfaces or [
        PreviewSurface(
            name=uim.surface.name,
            uim_source=uim_source,
            uim_rel_path="",
            html_name=href_map.get(uim.surface.name, surface_html_name(uim.surface.name)),
        )
    ]

    template = _jinja_env().get_template("preview.html.j2")
    return template.render(
        surface=uim.surface.name,
        body=body,
        css_vars=css_vars,
        state_json=json.dumps(state or {}),
        guard_field=guard_spec.field if guard_spec else None,
        entities=guard_spec.entities if guard_spec else [],
        guard_specs=guard_specs,
        event_contracts_json=json.dumps(event_contracts or {}),
        nav_surfaces=nav_surfaces,
        current_html=href_map.get(uim.surface.name, surface_html_name(uim.surface.name)),
        outgoing_links=[
            {
                "label": label,
                "href": href_map.get(target, surface_html_name(target)),
            }
            for label, target in outgoing_links(
                PreviewSurface(
                    name=uim.surface.name,
                    uim_source=uim_source,
                    uim_rel_path="",
                    html_name=href_map.get(uim.surface.name, surface_html_name(uim.surface.name)),
                )
            )
            if target in href_map
        ],
    )


def render_preview_index(
    surfaces: list[PreviewSurface],
    presentation_source: str,
) -> str:
    pres = yaml.safe_load(presentation_source) or {}
    declared = (pres.get("presentation_tokens") or {}).get("surfaces", {})
    href_map = surface_href_map(surfaces)
    entries = []
    for surface in surfaces:
        links = [
            {"label": label, "href": href_map.get(target, surface_html_name(target))}
            for label, target in outgoing_links(surface)
            if target in href_map
        ]
        entries.append(
            {
                "name": surface.name,
                "href": surface.html_name,
                "uim_path": surface.uim_rel_path or None,
                "has_uim": bool(surface.uim_source),
                "presentation": declared.get(surface.name),
                "links": links,
            }
        )
    template = _jinja_env().get_template("preview_index.html.j2")
    return template.render(surfaces=entries)


def write_preview_bundle(
    package: Package,
    out_dir: Path,
    *,
    state: dict[str, Any] | None = None,
) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    presentation_text = package.presentation.text if package.presentation else ""
    surfaces = discover_preview_surfaces(package)
    href_map = surface_href_map(surfaces)
    event_contracts = extract_event_contracts(package)
    written: list[Path] = []

    for surface in surfaces:
        if not surface.uim_source:
            continue
        html = render_preview_html(
            surface.uim_source,
            presentation_text,
            surface_name=surface.name,
            state=state,
            surfaces=surfaces,
            href_map=href_map,
            event_contracts=event_contracts,
        )
        path = out_dir / surface.html_name
        path.write_text(html, encoding="utf-8")
        written.append(path)

    index_path = out_dir / "index.html"
    index_path.write_text(render_preview_index(surfaces, presentation_text), encoding="utf-8")
    written.append(index_path)
    return written


def run_preview(
    path,
    *,
    surface: str | None = None,
    state_path: Path | None = None,
    port: int = 8765,
    out_path: Path | None = None,
    out_dir: Path | None = None,
    open_browser: bool = False,
) -> int:
    root = Path(path)
    package, diags = discover_package(root)
    if package is None or not package.uim_files:
        return 1

    state: dict[str, Any] = {}
    if state_path and state_path.is_file():
        state = json.loads(state_path.read_text(encoding="utf-8"))

    presentation_text = package.presentation.text if package.presentation else ""
    surfaces = discover_preview_surfaces(package)
    href_map = surface_href_map(surfaces)

    if out_dir:
        written = write_preview_bundle(package, out_dir, state=state)
        print(f"Wrote {len(written)} preview file(s) to {out_dir.resolve()}")
        if open_browser:
            webbrowser.open((out_dir / "index.html").resolve().as_uri())
        return 0

    target_surface = surface
    if target_surface is None and len(surfaces) == 1:
        target_surface = surfaces[0].name
    elif target_surface is None:
        target_surface = surfaces[0].name if surfaces else None

    uim_source = ""
    for item in surfaces:
        if item.name == target_surface and item.uim_source:
            uim_source = item.uim_source
            break
    if not uim_source:
        uim_source = package.uim_files[0].text

    html = render_preview_html(
        uim_source,
        presentation_text,
        surface_name=target_surface,
        state=state,
        surfaces=surfaces,
        href_map=href_map,
        event_contracts=extract_event_contracts(package),
    )

    if out_path:
        if out_path.is_dir():
            write_preview_bundle(package, out_path, state=state)
            if open_browser:
                webbrowser.open((out_path / "index.html").resolve().as_uri())
        else:
            out_path.write_text(html, encoding="utf-8")
            if open_browser:
                webbrowser.open(out_path.resolve().as_uri())
        return 0

    with TemporaryDirectory(prefix="hdss-preview-") as tmp:
        tmp_path = Path(tmp)
        write_preview_bundle(package, tmp_path, state=state)
        serve_root = tmp_path

        class Handler(SimpleHTTPRequestHandler):
            def __init__(self, *args, **kwargs):
                super().__init__(*args, directory=str(serve_root), **kwargs)

        server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
        url = f"http://127.0.0.1:{port}/"
        print(f"Preview at {url}")
        if open_browser:
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            server.server_close()
    return 0
