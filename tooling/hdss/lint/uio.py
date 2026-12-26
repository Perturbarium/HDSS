from __future__ import annotations

import re

from hdss.diagnostics import Diagnostic, Severity
from hdss.parse.common import ParseError
from hdss.parse.uio.parse import UioFile, parse_uio


def lint_uio(uio: UioFile) -> list[Diagnostic]:
    diagnostics: list[Diagnostic] = []
    if not uio.io_namespace:
        diagnostics.append(
            Diagnostic(
                code="UIO001",
                severity=Severity.ERROR,
                message="Missing root <IO:...>",
                path=uio.path,
            )
        )

    numeric_suffix = re.compile(r"::\w+_\d+$")
    frame_ids = [f.frame_id for f in uio.frames]
    for frame_id in frame_ids:
        if numeric_suffix.match(frame_id):
            diagnostics.append(
                Diagnostic(
                    code="UIO008",
                    severity=Severity.ERROR,
                    message=(
                        f"Frame {frame_id} uses ambiguous numeric suffix; "
                        "use semantic slugs (context, signature, or overload < {{ }})."
                    ),
                    path=uio.path,
                )
            )
    if len(frame_ids) != len(set(frame_ids)):
        diagnostics.append(
            Diagnostic(
                code="UIO002",
                severity=Severity.ERROR,
                message="Duplicate frame ID in IO namespace",
                path=uio.path,
            )
        )

    for frame in uio.frames:
        if not frame.schema_name:
            diagnostics.append(
                Diagnostic(
                    code="UIO003",
                    severity=Severity.ERROR,
                    message=f"Frame {frame.frame_id} missing $ schema",
                    path=uio.path,
                )
            )
        seen_names: set[str] = set()
        for fld in frame.fields:
            if fld["name"] in seen_names:
                diagnostics.append(
                    Diagnostic(
                        code="UIO006",
                        severity=Severity.ERROR,
                        message=f"Frame {frame.frame_id} duplicate field {fld['name']} in base schema",
                        path=uio.path,
                    )
                )
            seen_names.add(fld["name"])
        cumulative = set(seen_names)
        for i, ext in enumerate(frame.overload_extensions):
            if not ext:
                diagnostics.append(
                    Diagnostic(
                        code="UIO007",
                        severity=Severity.WARNING,
                        message=f"Frame {frame.frame_id} overload step {i + 1} is empty",
                        path=uio.path,
                    )
                )
            for fld in ext:
                if fld["name"] in cumulative:
                    diagnostics.append(
                        Diagnostic(
                            code="UIO006",
                            severity=Severity.ERROR,
                            message=(
                                f"Frame {frame.frame_id} overload step {i + 1} "
                                f"redeclares field {fld['name']}"
                            ),
                            path=uio.path,
                        )
                    )
                cumulative.add(fld["name"])

    for junction in uio.junctions:
        for route in junction.routes:
            if route.kind == "ingress" and not route.event:
                diagnostics.append(
                    Diagnostic(
                        code="UIO004",
                        severity=Severity.ERROR,
                        message=f"Ingress route missing ULM event target for {route.frame_id}",
                        path=uio.path,
                    )
                )
            if route.kind == "egress" and not route.payload and route.event:
                if not route.event.startswith("[Payload:"):
                    diagnostics.append(
                        Diagnostic(
                            code="UIO005",
                            severity=Severity.ERROR,
                            message=f"Egress route must source [Payload:...]: {route.event}",
                            path=uio.path,
                        )
                    )

    return diagnostics


def parse_uio_file(text: str, path: str) -> tuple[UioFile | None, list[Diagnostic]]:
    try:
        return parse_uio(text, path=path), []
    except ParseError as exc:
        return None, [
            Diagnostic(
                code="UIO000",
                severity=Severity.ERROR,
                message=str(exc),
                path=path,
                line=exc.line,
                col=exc.col,
            )
        ]
