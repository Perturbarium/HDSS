from __future__ import annotations

import re
from dataclasses import dataclass

import yaml

from hdss.manifest.package import Package
from hdss.parse.uim.parse import parse_uim
from hdss.preview.render import extract_surface_links

SURFACE_FILENAME_RE = re.compile(r"[^A-Za-z0-9_-]+")


@dataclass(frozen=True)
class PreviewSurface:
    name: str
    uim_source: str
    uim_rel_path: str
    html_name: str


def surface_html_name(surface_name: str) -> str:
    safe = SURFACE_FILENAME_RE.sub("_", surface_name).strip("_") or "surface"
    return f"{safe}.html"


def discover_preview_surfaces(package: Package) -> list[PreviewSurface]:
    presentation = yaml.safe_load(package.presentation.text) if package.presentation else {}
    declared = set((presentation.get("presentation_tokens") or {}).get("surfaces", {}).keys())

    surfaces: list[PreviewSurface] = []
    seen: set[str] = set()
    for uim_file in package.uim_files:
        uim = parse_uim(uim_file.text, path=uim_file.rel_path)
        name = uim.surface.name
        if name in seen:
            continue
        seen.add(name)
        surfaces.append(
            PreviewSurface(
                name=name,
                uim_source=uim_file.text,
                uim_rel_path=uim_file.rel_path,
                html_name=surface_html_name(name),
            )
        )

    for surface_name in sorted(declared):
        if surface_name in seen:
            continue
        surfaces.append(
            PreviewSurface(
                name=surface_name,
                uim_source="",
                uim_rel_path="",
                html_name=surface_html_name(surface_name),
            )
        )

    return surfaces


def surface_href_map(surfaces: list[PreviewSurface]) -> dict[str, str]:
    return {surface.name: surface.html_name for surface in surfaces}


def outgoing_links(surface: PreviewSurface) -> list[tuple[str, str]]:
    if not surface.uim_source:
        return []
    uim = parse_uim(surface.uim_source, path=surface.uim_rel_path or None)
    return [(link.label, link.target_surface) for link in extract_surface_links(uim)]
