from __future__ import annotations

import re

from typing import Any

from hdss.diagnostics import Diagnostic, Severity
from hdss.symbols.registry import PackageIndex


def _ref_str(value: str | Any) -> str:
    if isinstance(value, str):
        return value
    return str(value)


def lint_cross(index: PackageIndex) -> list[Diagnostic]:
    diagnostics: list[Diagnostic] = []
    if index.ulm and index.uio:
        diagnostics.extend(_lint_payload_field_parity(index))
    if not index.ulm or not index.uio or not index.uim:
        return diagnostics

    for frame_id, event in index.uio.ingress_routes:
        event = _ref_str(event)
        event_name = _event_name(event)
        if event_name and event_name not in index.ulm.server_events:
            if event_name not in index.ulm.client_events:
                if event_name not in index.ulm.events:
                    diagnostics.append(
                        Diagnostic(
                            code="XREF001",
                            severity=Severity.ERROR,
                            message=f"UIO ingress {frame_id} targets undeclared ULM event {event}",
                        )
                    )

    for payload_event, frame_id in index.uio.egress_routes:
        payload_event = _ref_str(payload_event)
        payload_name = _payload_name(payload_event)
        if payload_name and payload_name not in index.ulm.payloads:
            diagnostics.append(
                Diagnostic(
                    code="XREF002",
                    severity=Severity.ERROR,
                    message=f"UIO egress {frame_id} sources undeclared ULM payload {payload_event}",
                )
            )

    for payload in index.ulm.payloads:
        if payload not in index.uio.schemas:
            diagnostics.append(
                Diagnostic(
                    code="XREF003",
                    severity=Severity.ERROR,
                    message=f"ULM [Payload:{payload}] has no matching UIO $ schema",
                )
            )

    for affordance in index.uim.affordances:
        props = {p["name"]: p["value"] for p in affordance.get("props", [])}
        on_event = props.get("on")
        if on_event:
            event_name = _event_name(str(on_event))
            if event_name and event_name not in index.ulm.client_events:
                if event_name not in index.ulm.events:
                    diagnostics.append(
                        Diagnostic(
                            code="XREF004",
                            severity=Severity.ERROR,
                            message=f"UIM affordance binds undeclared ULM event {on_event}",
                        )
                    )
        bind = props.get("bind")
        if bind:
            domain_match = re.search(r"<Domain:([^>]+)>", str(bind))
            if domain_match and domain_match.group(1) not in index.domains:
                diagnostics.append(
                    Diagnostic(
                        code="XREF005",
                        severity=Severity.ERROR,
                        message=f"UIM bind references wrong domain: {bind}",
                    )
                )

    for guard in index.uim.guards:
        for match in re.finditer(r"<(\w+):(\w+)>", guard):
            entity = match.group(2)
            if entity not in index.ulm.entities:
                diagnostics.append(
                    Diagnostic(
                        code="XREF006",
                        severity=Severity.ERROR,
                        message=f"UIM guard references undeclared ULM entity <{match.group(1)}:{entity}>",
                    )
                )

    for service in index.ulm.services:
        if service not in index.services:
            diagnostics.append(
                Diagnostic(
                    code="XREF007",
                    severity=Severity.WARNING,
                    message=f"ULM service <Service:{service}> not declared in environment.schema.yaml",
                )
            )

    return diagnostics


def _field_satisfies_schema(ulm_field: str, schema_fields: set[str]) -> bool:
    ulm_norm = ulm_field.lower().replace("_", "")
    for schema_field in schema_fields:
        schema_norm = schema_field.lower().replace("_", "")
        if ulm_norm == schema_norm:
            return True
        if ulm_norm in schema_norm or schema_norm.startswith(ulm_norm):
            return True
    return False


def _lint_payload_field_parity(index: PackageIndex) -> list[Diagnostic]:
    diagnostics: list[Diagnostic] = []
    if not index.ulm or not index.uio:
        return diagnostics

    for payload_name, ulm_fields in index.ulm.payload_fields.items():
        schema_fields_list = index.uio.schemas.get(payload_name, [])
        schema_fields = {f["name"] for f in schema_fields_list}
        if not schema_fields:
            continue
        for field_name in ulm_fields:
            if not _field_satisfies_schema(field_name, schema_fields):
                diagnostics.append(
                    Diagnostic(
                        code="XREF008",
                        severity=Severity.ERROR,
                        message=(
                            f"ULM [Payload:{payload_name}] field {field_name} "
                            f"not satisfiable by UIO ${payload_name} schema "
                            f"({', '.join(sorted(schema_fields))})"
                        ),
                    )
                )
    return diagnostics


def _event_name(event_ref: str) -> str | None:
    match = re.match(r"\[(ClientEvent|ServerEvent|Event):(\w+)\]", event_ref)
    return match.group(2) if match else None


def _payload_name(payload_ref: str) -> str | None:
    match = re.match(r"\[Payload:(\w+)\]", payload_ref)
    return match.group(1) if match else None
