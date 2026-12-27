from __future__ import annotations

import re
from typing import Any

from hdss.manifest.package import Package
from hdss.parse.uio.parse import parse_uio

DOMAIN_RE = re.compile(r"^<Domain:([A-Za-z_][A-Za-z0-9_]*)>", re.MULTILINE)
HANDLER_HEADER_RE = re.compile(
    r"(\[(?:ClientEvent|ServerEvent|Event):[A-Za-z_][A-Za-z0-9_]*\])\s*->\s*\{",
)
GUARD_NEQ_EMPTY_RE = re.compile(r'\?\s*\.([A-Za-z_][A-Za-z0-9_]*)\s*!=\s*""')
GUARD_BARE_TRUTHY_RE = re.compile(r'^\s*\?\s*\.([A-Za-z_][A-Za-z0-9_]*)\s*$', re.MULTILINE)
GUARD_EQ_STR_RE = re.compile(r'\?\s*\.([A-Za-z_][A-Za-z0-9_]*)\s*==\s*"([^"]*)"')
SERVICE_CALL_RE = re.compile(r"!\s*(<Service:[A-Za-z_][A-Za-z0-9_]*>\.[A-Za-z_][A-Za-z0-9_]*\([^)]*\))")
PAYLOAD_REF_RE = re.compile(r"\[Payload:([A-Za-z_][A-Za-z0-9_]*)\b")


def _extract_balanced_block(text: str, open_brace_idx: int) -> tuple[str, int]:
    depth = 1
    pos = open_brace_idx + 1
    while pos < len(text) and depth > 0:
        ch = text[pos]
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
        pos += 1
    return text[open_brace_idx + 1 : pos - 1], pos


def extract_event_contracts(package: Package) -> dict[str, dict[str, Any]]:
    payload_to_frame: dict[str, str] = {}
    for uio_file in package.uio_files:
        try:
            uio = parse_uio(uio_file.text, path=uio_file.rel_path)
        except Exception:  # noqa: BLE001
            continue
        for junction in uio.junctions:
            for route in junction.routes:
                if route.kind == "egress" and route.payload and route.frame_id:
                    m = PAYLOAD_REF_RE.search(route.payload)
                    if m:
                        payload_to_frame[m.group(1)] = route.frame_id

    contracts: dict[str, dict[str, Any]] = {}
    for ulm_file in package.ulm_files:
        text = ulm_file.text
        dm = DOMAIN_RE.search(text)
        domain = dm.group(1) if dm else ""

        for match in HANDLER_HEADER_RE.finditer(text):
            event_ref = match.group(1)
            guard_block, after_guard = _extract_balanced_block(text, match.end() - 1)
            arrow_idx = text.find("=>", after_guard)
            body_block = ""
            if arrow_idx != -1:
                brace_idx = text.find("{", arrow_idx)
                if brace_idx != -1 and brace_idx - arrow_idx < 12:
                    body_block, _ = _extract_balanced_block(text, brace_idx)

            guards: list[dict[str, str]] = []
            seen_guard_fields: set[str] = set()
            for gm in GUARD_NEQ_EMPTY_RE.finditer(guard_block):
                field = gm.group(1)
                seen_guard_fields.add(field)
                guards.append(
                    {
                        "field": field,
                        "op": "!=",
                        "value": "",
                        "raw": f'? .{field} != ""',
                    }
                )
            for gm in GUARD_BARE_TRUTHY_RE.finditer(guard_block):
                field = gm.group(1)
                if field not in seen_guard_fields:
                    seen_guard_fields.add(field)
                    guards.append(
                        {
                            "field": field,
                            "op": "!=",
                            "value": "",
                            "raw": f"? .{field}",
                        }
                    )
            for gm in GUARD_EQ_STR_RE.finditer(guard_block):
                field, val = gm.group(1), gm.group(2)
                guards.append(
                    {
                        "field": field,
                        "op": "==",
                        "value": val,
                        "raw": f'? .{field} == "{val}"',
                    }
                )

            services = [sm.group(1) for sm in SERVICE_CALL_RE.finditer(body_block)]
            payloads = list(dict.fromkeys(pm.group(1) for pm in PAYLOAD_REF_RE.finditer(body_block)))
            frames = [payload_to_frame[p] for p in payloads if p in payload_to_frame]

            contracts[event_ref] = {
                "domain": domain,
                "source": ulm_file.rel_path,
                "guards": guards,
                "services": services,
                "payloads": payloads,
                "frames": frames,
            }

    return contracts
