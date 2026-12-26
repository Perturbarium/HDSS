from __future__ import annotations

import yaml

from hdss.diagnostics import Diagnostic, Severity
from hdss.manifest.package import MemberFile


def load_presentation(member: MemberFile) -> dict:
    return yaml.safe_load(member.text) or {}


def lint_presentation(
    member: MemberFile,
    referenced_tokens: set[str],
) -> list[Diagnostic]:
    diagnostics: list[Diagnostic] = []
    try:
        data = load_presentation(member)
    except yaml.YAMLError as exc:
        return [
            Diagnostic(
                code="MAN001",
                severity=Severity.ERROR,
                message=f"Invalid YAML: {exc}",
                path=member.rel_path,
            )
        ]

    if "presentation_tokens" not in data:
        diagnostics.append(
            Diagnostic(
                code="MAN001",
                severity=Severity.ERROR,
                message="Missing presentation_tokens root key",
                path=member.rel_path,
            )
        )
        return diagnostics

    known_tokens = _collect_token_names(data.get("presentation_tokens", {}))
    for token in sorted(referenced_tokens):
        if token not in known_tokens and not _is_builtin_token(token):
            diagnostics.append(
                Diagnostic(
                    code="MAN002",
                    severity=Severity.ERROR,
                    message=f"Referenced presentation token not declared: ${token}",
                    path=member.rel_path,
                    hint="Add token under presentation_tokens in presentation.yaml",
                )
            )
    return diagnostics


def _collect_token_names(node, prefix: str = "") -> set[str]:
    names: set[str] = set()
    if isinstance(node, dict):
        for key, value in node.items():
            path = f"{prefix}-{key}" if prefix else str(key)
            names.add(path.replace("_", "-"))
            names.add(str(key))
            names.update(_collect_token_names(value, path))
            if isinstance(value, str) and value.startswith("$"):
                names.add(value[1:])
    elif isinstance(node, list):
        for item in node:
            names.update(_collect_token_names(item, prefix))
    elif isinstance(node, str) and node.startswith("$"):
        names.add(node[1:])
    return names


def _is_builtin_token(token: str) -> bool:
    builtins = {
        "accent",
        "danger",
        "surface-border",
        "surface-primary",
        "spacing-2",
    }
    return token in builtins or token.startswith("spacing-")
