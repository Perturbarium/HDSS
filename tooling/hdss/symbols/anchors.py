from __future__ import annotations

import re

from hdss.bundle.manifest_text import AnchorEntry
from hdss.diagnostics import Diagnostic, Severity
from hdss.manifest.package import Package
from hdss.symbols.registry import PackageIndex


def verify_anchors(
    package: Package,
    anchors: list[AnchorEntry],
    *,
    path: str = "@manifest",
) -> list[Diagnostic]:
    from hdss.lint.runner import build_package_index

    diagnostics: list[Diagnostic] = []
    try:
        pkg_index = build_package_index(package, parse=True)
    except Exception as exc:  # noqa: BLE001
        return [
            Diagnostic(
                code="AIO003",
                severity=Severity.ERROR,
                message=f"Cannot verify anchors: {exc}",
            )
        ]

    for anchor in anchors:
        if anchor.ulm and not _anchor_ulm_exists(anchor.ulm, pkg_index):
            diagnostics.append(
                Diagnostic(
                    code="AIO003",
                    severity=Severity.ERROR,
                    message=f"Anchor unresolved: {anchor.id} ulm={anchor.ulm}",
                    path=path,
                )
            )
        if anchor.uio_frame and pkg_index.uio and anchor.uio_frame not in pkg_index.uio.frames:
            diagnostics.append(
                Diagnostic(
                    code="AIO003",
                    severity=Severity.ERROR,
                    message=f"Anchor unresolved: {anchor.id} uio frame={anchor.uio_frame}",
                    path=path,
                )
            )
        schema = (anchor.uio_schema or "").lstrip("$")
        if schema and pkg_index.uio and schema not in pkg_index.uio.schemas:
            diagnostics.append(
                Diagnostic(
                    code="AIO003",
                    severity=Severity.ERROR,
                    message=f"Anchor unresolved: {anchor.id} uio schema={schema}",
                    path=path,
                )
            )
        if anchor.uim_slots and pkg_index.uim:
            for slot in anchor.uim_slots:
                if slot not in pkg_index.uim.slots:
                    diagnostics.append(
                        Diagnostic(
                            code="AIO003",
                            severity=Severity.ERROR,
                            message=f"Anchor unresolved: {anchor.id} uim slot={slot}",
                            path=path,
                        )
                    )
    return diagnostics


def anchors_from_dicts(anchor_dicts: list[dict]) -> list[AnchorEntry]:
    anchors: list[AnchorEntry] = []
    for a in anchor_dicts:
        uio = a.get("uio") or {}
        uim = a.get("uim") or {}
        anchors.append(
            AnchorEntry(
                id=a["id"],
                ulm=a.get("ulm"),
                uio_frame=uio.get("frame"),
                uio_schema=uio.get("schema"),
                uio_junction=uio.get("junction"),
                uim_slots=list(uim.get("slots", [])),
            )
        )
    return anchors


def _anchor_ulm_exists(ulm_ref: str, index: PackageIndex) -> bool:
    if not index.ulm:
        return False
    event = re.match(r"\[(ClientEvent|ServerEvent|Event):(\w+)\]", ulm_ref)
    if event:
        kind, name = event.group(1), event.group(2)
        if kind == "ClientEvent":
            return name in index.ulm.client_events
        if kind == "ServerEvent":
            return name in index.ulm.server_events
        return name in index.ulm.events
    payload = re.match(r"\[Payload:(\w+)\]", ulm_ref)
    if payload:
        return payload.group(1) in index.ulm.payloads
    entity = re.match(r"<(\w+):(\w+)>", ulm_ref)
    if entity:
        return entity.group(2) in index.ulm.entities
    return False


def build_anchors(index_data: PackageIndex) -> list[dict]:
    anchors: list[dict] = []
    if not index_data.ulm or not index_data.uio or not index_data.uim:
        return anchors

    if "RequestLogin" in index_data.ulm.client_events:
        anchors.append(
            {
                "id": "anchor.login.request",
                "ulm": "[ClientEvent:RequestLogin]",
                "uio": {"frame": "::0x01", "schema": "$LoginRequest"},
                "uim": {
                    "slots": sorted(
                        s
                        for s in ("username", "password", "submit")
                        if s in index_data.uim.slots
                    )
                },
            }
        )
    if "LoginResponse" in index_data.ulm.payloads:
        anchors.append(
            {
                "id": "anchor.login.response",
                "ulm": "[Payload:LoginResponse]",
                "uio": {"frame": "::0x02", "schema": "$LoginResponse"},
                "uim": {
                    "slots": sorted(
                        s for s in ("error", "ban", "ok") if s in index_data.uim.slots
                    )
                },
            }
        )
    if "OnLoginPayloadReceived" in index_data.ulm.server_events:
        anchors.append(
            {
                "id": "anchor.login.ingress",
                "ulm": "[ServerEvent:OnLoginPayloadReceived]",
                "uio": {"frame": "::0x01", "junction": "[Ingress: Stream]"},
            }
        )
    entity_slots = {
        "InvalidCredentials": "error",
        "Banned": "ban",
        "Success": "ok",
    }
    for entity, slot in entity_slots.items():
        if entity in index_data.ulm.entities and slot in index_data.uim.slots:
            anchors.append(
                {
                    "id": f"anchor.auth.{entity.lower()}",
                    "ulm": f"<AuthStatus:{entity}>",
                    "uim": {"slots": [slot]},
                }
            )
    return anchors
