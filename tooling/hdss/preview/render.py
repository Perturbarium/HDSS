from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from hdss.parse.uim.parse import UimFile, UimRegion, UimSlot
from hdss.preview.ir import LayoutNode

GUARD_ENTITY_RE = re.compile(r"\.(\w+)\s*==\s*<(\w+):(\w+)>")
SURFACE_REF_RE = re.compile(r"<Surface:(?P<name>[A-Za-z_][A-Za-z0-9_]*)>")


@dataclass
class GuardStateSpec:
    field: str
    entities: list[str]


@dataclass
class SurfaceLink:
    label: str
    target_surface: str


def extract_guard_states(uim: UimFile) -> list[GuardStateSpec]:
    fields: dict[str, list[str]] = {}
    seen_per_field: dict[str, set[str]] = {}

    def walk(region: UimRegion) -> None:
        for child in region.children:
            if isinstance(child, UimRegion):
                walk(child)
            elif isinstance(child, UimSlot) and child.guard:
                match = GUARD_ENTITY_RE.search(child.guard)
                if not match:
                    continue
                field_name = match.group(1)
                entity = match.group(3)
                seen = seen_per_field.setdefault(field_name, set())
                if entity not in seen:
                    seen.add(entity)
                    fields.setdefault(field_name, []).append(entity)

    for region in uim.surface.regions:
        walk(region)

    return [GuardStateSpec(field=name, entities=vals) for name, vals in fields.items()]


def extract_guard_state(uim: UimFile) -> GuardStateSpec | None:
    states = extract_guard_states(uim)
    return states[0] if states else None


def extract_surface_links(uim: UimFile) -> list[SurfaceLink]:
    links: list[SurfaceLink] = []

    def walk(region: UimRegion) -> None:
        for child in region.children:
            if isinstance(child, UimRegion):
                walk(child)
            elif isinstance(child, UimSlot) and child.affordance:
                if child.affordance.get("role") != "Link":
                    continue
                target = _affordance_surface_target(child.affordance)
                if target:
                    links.append(
                        SurfaceLink(
                            label=child.text or target,
                            target_surface=target,
                        )
                    )

    for region in uim.surface.regions:
        walk(region)
    return links


def _affordance_surface_target(affordance: dict[str, Any]) -> str | None:
    for prop in affordance.get("props", []):
        val = prop.get("value")
        if not isinstance(val, str):
            continue
        match = SURFACE_REF_RE.search(val)
        if match:
            return match.group("name")
        if prop.get("name") == "target" and val:
            return val.strip()
    return None


def uim_to_ir(uim: UimFile, state: dict[str, Any] | None = None) -> LayoutNode:
    state = state or {}
    guard_spec = extract_guard_state(uim)
    surface = LayoutNode(
        kind="Surface",
        props={
            "name": uim.surface.name,
            "directives": uim.surface.directives,
        },
        children=[
            _region_to_ir(region, state, guard_spec.field if guard_spec else None)
            for region in uim.surface.regions
        ],
    )
    return surface


def _region_to_ir(
    region: UimRegion,
    state: dict[str, Any],
    guard_field: str | None,
) -> LayoutNode:
    node = LayoutNode(
        kind=region.primitive,
        props={"region": region.name, "args": region.primitive_args},
        children=[],
    )
    for child in region.children:
        if isinstance(child, UimRegion):
            node.children.append(_region_to_ir(child, state, guard_field))
        elif isinstance(child, UimSlot):
            node.children.append(_slot_to_ir(child, state, guard_field))
    return node


def _slot_to_ir(
    slot: UimSlot,
    state: dict[str, Any],
    guard_field: str | None,
) -> LayoutNode:
    slot_guard_field, guard_value = _guard_field_and_value(slot.guard) if slot.guard else (None, None)
    effective_field = slot_guard_field or guard_field
    visible = True
    if guard_value:
        visible = _guard_matches_state(guard_value, state, effective_field)
    role = "Slot"
    props: dict[str, Any] = {"slot": slot.name}
    if slot.affordance:
        role = slot.affordance.get("role", "Affordance")
        props["affordance"] = slot.affordance
    if slot.presentation:
        props["presentation"] = slot.presentation
    return LayoutNode(
        kind=role,
        props=props,
        text=slot.text,
        slot=slot.name,
        visible=visible,
        guard_value=guard_value,
        guard_field=effective_field if guard_value else None,
    )


def _guard_field_and_value(guard: str) -> tuple[str | None, str | None]:
    match = GUARD_ENTITY_RE.search(guard)
    if not match:
        return None, None
    return match.group(1), match.group(3)


def _guard_entity_value(guard: str) -> str | None:
    return _guard_field_and_value(guard)[1]


def _guard_matches_state(
    guard_value: str,
    state: dict[str, Any],
    guard_field: str | None,
) -> bool:
    if not guard_field:
        return False
    current = state.get(guard_field)
    if current is None:
        return False
    if isinstance(current, str):
        return current == guard_value or current.endswith(guard_value)
    return bool(current)
