from __future__ import annotations

import re
from dataclasses import dataclass, field

from hdss.parse.ulm.ast import (
    BindingStmt,
    Block,
    BranchStmt,
    EventHandler,
    ExitStmt,
    GuardStmt,
    MutationStmt,
    UlmProgram,
)

FIELD_ACCESS_RE = re.compile(r"^(?P<prefix>[\$]?)(?P<path>[\w.]+)$")
SERVICE_KEY = tuple[str, str]


@dataclass
class BindingShape:
    binding: str
    service: str | None = None
    method: str | None = None
    fields: set[str] = field(default_factory=set)
    tested_fields: set[str] = field(default_factory=set)
    used_in_mutation: bool = False
    is_query_binding: bool = False


@dataclass
class DomainInference:
    bindings_by_name: dict[str, BindingShape] = field(default_factory=dict)
    bindings_by_service: dict[SERVICE_KEY, BindingShape] = field(default_factory=dict)


def infer_program(program: UlmProgram) -> DomainInference:
    inference = DomainInference()
    for event in program.events:
        _walk_event(event, inference)
    for shape in inference.bindings_by_name.values():
        shape.tested_fields.update(shape.fields)
    return inference


def merge_inferences(items: list[DomainInference]) -> DomainInference:
    merged = DomainInference()
    for inference in items:
        for name, shape in inference.bindings_by_name.items():
            target = merged.bindings_by_name.setdefault(
                name,
                BindingShape(binding=name, service=shape.service, method=shape.method),
            )
            if shape.service:
                target.service = shape.service
                target.method = shape.method
            target.fields.update(shape.fields)
            target.tested_fields.update(shape.tested_fields)
            target.used_in_mutation = target.used_in_mutation or shape.used_in_mutation
            target.is_query_binding = target.is_query_binding or shape.is_query_binding
            if shape.service and shape.method:
                merged.bindings_by_service[(shape.service, shape.method)] = target
    return merged


def _walk_event(event: EventHandler, inference: DomainInference) -> None:
    for guard in event.pre_guards:
        if isinstance(guard, GuardStmt):
            _scan_expr_fields(guard.expr.raw, inference, tested=True)
        elif isinstance(guard, BindingStmt):
            _register_binding(guard, inference)
    _walk_block(event.body, inference)
    if event.fallback:
        _walk_block(event.fallback, inference)


def _walk_block(block: Block, inference: DomainInference) -> None:
    for stmt in block.stmts:
        if isinstance(stmt, GuardStmt):
            _scan_expr_fields(stmt.expr.raw, inference, tested=True)
        elif isinstance(stmt, BindingStmt):
            _register_binding(stmt, inference)
        elif isinstance(stmt, MutationStmt):
            _scan_mutation(stmt.body, inference)
        elif isinstance(stmt, BranchStmt):
            _scan_branch_fields(stmt, inference)
            _walk_block(stmt.then_block, inference)
            if stmt.else_block:
                _walk_block(stmt.else_block, inference)


def _register_binding(stmt: BindingStmt, inference: DomainInference) -> None:
    shape = inference.bindings_by_name.setdefault(
        stmt.binding,
        BindingShape(binding=stmt.binding, service=stmt.service, method=stmt.method),
    )
    shape.service = stmt.service
    shape.method = stmt.method
    shape.is_query_binding = True
    inference.bindings_by_service[(stmt.service, stmt.method)] = shape


def _scan_branch_fields(stmt: BranchStmt, inference: DomainInference) -> None:
    binding, fld = parse_field_ref(stmt.left)
    if binding:
        shape = inference.bindings_by_name.setdefault(
            binding,
            BindingShape(binding=binding),
        )
        shape.fields.add(fld)
        shape.tested_fields.add(fld)
    _scan_expr_fields(stmt.right, inference, tested=True)


def _scan_expr_fields(expr: str, inference: DomainInference, *, tested: bool) -> None:
    for binding, fld in find_field_refs(expr):
        shape = inference.bindings_by_name.setdefault(binding, BindingShape(binding=binding))
        shape.fields.add(fld)
        if tested:
            shape.tested_fields.add(fld)


def _scan_mutation(body: str, inference: DomainInference) -> None:
    for binding, fld in find_field_refs(body):
        shape = inference.bindings_by_name.setdefault(binding, BindingShape(binding=binding))
        shape.fields.add(fld)
        shape.used_in_mutation = True
    bind_match = re.search(r"\$(\w+)", body)
    if bind_match:
        shape = inference.bindings_by_name.setdefault(
            bind_match.group(1),
            BindingShape(binding=bind_match.group(1)),
        )
        shape.used_in_mutation = True


def parse_field_ref(left: str) -> tuple[str | None, str]:
    left = left.strip()
    if left.startswith("$"):
        parts = left[1:].split(".", 1)
        if len(parts) == 2:
            return parts[0], parts[1]
        return parts[0], "__self__"
    if left.startswith("."):
        return None, left[1:]
    return None, left


def find_field_refs(text: str) -> list[tuple[str | None, str]]:
    refs: list[tuple[str | None, str]] = []
    for match in re.finditer(r"\$(\w+)\.(\w+)", text):
        refs.append((match.group(1), match.group(2)))
    for match in re.finditer(r"(?<![\w$])\.(\w+)", text):
        refs.append((None, match.group(1)))
    return refs


def normalize_literal(raw: str) -> str:
    value = raw.strip()
    if value.startswith('"') and value.endswith('"'):
        return value[1:-1]
    if value.startswith("<") and value.endswith(">"):
        return value
    return value.lower()


def is_opaque_binding(shape: BindingShape | None) -> bool:
    if shape is None or not shape.is_query_binding:
        return False
    return len(shape.tested_fields) == 0
