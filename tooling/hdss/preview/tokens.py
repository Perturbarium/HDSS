from __future__ import annotations

from typing import Any


DEFAULT_TOKENS = {
    "accent": "#3b82f6",
    "danger": "#ef4444",
    "surface-border": "#cbd5e1",
    "surface-primary": "#f8fafc",
    "spacing-2": "8px",
}


def presentation_to_css_vars(
    data: dict[str, Any],
    *,
    surface_name: str | None = None,
) -> dict[str, str]:
    vars_map = dict(DEFAULT_TOKENS)
    tokens = data.get("presentation_tokens", {})
    density = tokens.get("density", {}).get("comfortable", {})
    if "spacing_unit" in density:
        unit = density["spacing_unit"]
        vars_map["spacing-2"] = f"{unit * 2}px"
        vars_map["spacing-unit"] = f"{unit}px"
    roles = tokens.get("roles", {})
    for role, props in roles.items():
        if isinstance(props, dict):
            for key, value in props.items():
                if isinstance(value, str) and value.startswith("$"):
                    vars_map[value[1:]] = vars_map.get(value[1:], "#666")
    surfaces = tokens.get("surfaces", {})
    surface_defaults = tokens.get("surface_defaults", {})
    surface_props: dict[str, Any] = {}
    if isinstance(surface_defaults, dict):
        surface_props.update(surface_defaults)
    if surface_name and surface_name in surfaces:
        override = surfaces[surface_name]
        if isinstance(override, dict):
            surface_props.update(override)
    elif surfaces:
        first = next(iter(surfaces.values()), {})
        if isinstance(first, dict):
            surface_props.update(first)
    if isinstance(surface_props, dict):
        bg = surface_props.get("background")
        if isinstance(bg, str) and bg.startswith("$"):
            vars_map[bg[1:]] = vars_map.get(bg[1:], "#fff")
        max_width = surface_props.get("max_width")
        if max_width:
            value = str(max_width).strip('"')
            if value.endswith("%"):
                pct = float(value.rstrip("%"))
                vars_map["surface-max-width"] = f"{max(320, int(960 * pct / 100))}px"
            elif value.isdigit():
                vars_map["surface-max-width"] = f"{value}px"
            else:
                vars_map["surface-max-width"] = value
    return vars_map
