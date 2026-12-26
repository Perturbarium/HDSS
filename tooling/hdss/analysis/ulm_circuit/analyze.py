from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum

from hdss.analysis.ulm_circuit.infer import (
    DomainInference,
    infer_program,
    is_opaque_binding,
    normalize_literal,
    parse_field_ref,
)
from hdss.diagnostics import Diagnostic, Severity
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


class TestResult(str, Enum):
    SAT = "sat"
    UNSAT = "unsat"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class FieldKey:
    binding: str | None
    field: str


@dataclass
class PathState:
    terminated: bool = False
    facts: dict[FieldKey, str] = field(default_factory=dict)


def _severity(*, proven: bool, strict: bool) -> Severity:
    if proven and strict:
        return Severity.ERROR
    return Severity.WARNING


def analyze_program(
    program: UlmProgram,
    *,
    merged_inference: DomainInference | None = None,
    strict: bool = False,
) -> list[Diagnostic]:
    inference = merged_inference or infer_program(program)
    diagnostics: list[Diagnostic] = []
    path = program.path

    for event in program.events:
        pre_diags, entry_state = _analyze_event_pre(event, path, strict)
        diagnostics.extend(pre_diags)
        if any(d.code == "ULM012" for d in pre_diags):
            continue
        diagnostics.extend(
            _analyze_block(event.body, entry_state, inference, path, strict)
        )

    return diagnostics


def _diag(
    code: str,
    message: str,
    *,
    span_line: int,
    path: str | None,
    proven: bool,
    strict: bool,
) -> Diagnostic:
    return Diagnostic(
        code=code,
        severity=_severity(proven=proven, strict=strict),
        message=message,
        path=path,
        line=span_line,
    )


def _analyze_event_pre(
    event: EventHandler,
    path: str | None,
    strict: bool,
) -> tuple[list[Diagnostic], PathState]:
    diagnostics: list[Diagnostic] = []
    state = PathState()
    for guard in event.pre_guards:
        if isinstance(guard, GuardStmt):
            result, new_state = _apply_guard_expr(state, guard.expr.raw)
            if result == TestResult.UNSAT:
                diagnostics.append(
                    _diag(
                        "ULM012",
                        f"Event [{event.kind}:{event.name}] entry guard always false: {guard.expr.raw}",
                        span_line=guard.span.line,
                        path=path,
                        proven=True,
                        strict=strict,
                    )
                )
                return diagnostics, state
            if result == TestResult.SAT and _guard_redundant(state, guard.expr.raw):
                diagnostics.append(
                    _diag(
                        "ULM013",
                        f"Event [{event.kind}:{event.name}] entry guard always true (redundant): {guard.expr.raw}",
                        span_line=guard.span.line,
                        path=path,
                        proven=True,
                        strict=strict,
                    )
                )
            state = new_state
    return diagnostics, state


def _analyze_block(
    block: Block,
    state: PathState,
    inference: DomainInference,
    path: str | None,
    strict: bool,
) -> list[Diagnostic]:
    diagnostics: list[Diagnostic] = []
    current = _copy_state(state)

    for stmt in block.stmts:
        if current.terminated:
            diagnostics.append(
                _diag(
                    "ULM010",
                    "Unreachable statement after exit",
                    span_line=stmt.span.line,
                    path=path,
                    proven=True,
                    strict=strict,
                )
            )
            continue

        if isinstance(stmt, ExitStmt):
            current.terminated = True
            continue

        if isinstance(stmt, BindingStmt):
            shape = inference.bindings_by_name.get(stmt.binding)
            if is_opaque_binding(shape):
                diagnostics.append(
                    _diag(
                        "ULM015",
                        f"Binding ${stmt.binding} from {stmt.service}.{stmt.method} lacks field tests",
                        span_line=stmt.span.line,
                        path=path,
                        proven=False,
                        strict=strict,
                    )
                )
            continue

        if isinstance(stmt, GuardStmt):
            result, new_state = _apply_guard_expr(current, stmt.expr.raw)
            if result == TestResult.UNSAT:
                diagnostics.append(
                    _diag(
                        "ULM012",
                        f"Guard always false: {stmt.expr.raw}",
                        span_line=stmt.span.line,
                        path=path,
                        proven=True,
                        strict=strict,
                    )
                )
            elif result == TestResult.SAT and _guard_redundant(current, stmt.expr.raw):
                diagnostics.append(
                    _diag(
                        "ULM013",
                        f"Guard always true (redundant): {stmt.expr.raw}",
                        span_line=stmt.span.line,
                        path=path,
                        proven=True,
                        strict=strict,
                    )
                )
            current = new_state
            continue

        if isinstance(stmt, MutationStmt):
            if stmt.binding:
                shape = inference.bindings_by_name.get(stmt.binding)
                if shape and shape.is_query_binding and is_opaque_binding(shape):
                    diagnostics.append(
                        _diag(
                            "ULM015",
                            f"Binding ${stmt.binding} used in mutation without field tests",
                            span_line=stmt.span.line,
                            path=path,
                            proven=False,
                            strict=strict,
                        )
                    )
            continue

        if isinstance(stmt, BranchStmt):
            branch_diags, fallthrough = _analyze_branch_stmt(
                stmt, current, inference, path, strict
            )
            diagnostics.extend(branch_diags)
            current = fallthrough
            continue

    return diagnostics


def _analyze_branch_stmt(
    stmt: BranchStmt,
    state: PathState,
    inference: DomainInference,
    path: str | None,
    strict: bool,
) -> tuple[list[Diagnostic], PathState]:
    diagnostics: list[Diagnostic] = []
    binding, field = parse_field_ref(stmt.left)
    key = FieldKey(binding=binding, field=field)
    right = normalize_literal(stmt.right)

    then_result = _evaluate_test(state, key, stmt.op, right)
    if then_result == TestResult.UNSAT:
        diagnostics.append(
            _diag(
                "ULM011",
                f"Unreachable branch: {stmt.left} {stmt.op} {stmt.right}",
                span_line=stmt.span.line,
                path=path,
                proven=True,
                strict=strict,
            )
        )
        if stmt.else_block:
            diagnostics.append(
                _diag(
                    "ULM014",
                    f"Dead fallback (~): condition never false for {stmt.left} {stmt.op} {stmt.right}",
                    span_line=stmt.span.line,
                    path=path,
                    proven=True,
                    strict=strict,
                )
            )
            diagnostics.extend(
                _analyze_block(stmt.else_block, state, inference, path, strict)
            )
            return diagnostics, state
        return diagnostics, _apply_branch(state, key, stmt.op, right, take_then=False)

    then_state = _apply_branch(state, key, stmt.op, right, take_then=True)
    diagnostics.extend(
        _analyze_block(stmt.then_block, then_state, inference, path, strict)
    )
    then_exits = _block_always_exits(stmt.then_block)

    if stmt.else_block:
        else_entry = _evaluate_test(state, key, stmt.op, right)
        if else_entry == TestResult.SAT:
            diagnostics.append(
                _diag(
                    "ULM014",
                    f"Dead fallback (~): condition always true for {stmt.left} {stmt.op} {stmt.right}",
                    span_line=stmt.span.line,
                    path=path,
                    proven=True,
                    strict=strict,
                )
            )
        elif else_entry == TestResult.UNSAT:
            diagnostics.append(
                _diag(
                    "ULM014",
                    f"Dead fallback (~): condition never false for {stmt.left} {stmt.op} {stmt.right}",
                    span_line=stmt.span.line,
                    path=path,
                    proven=True,
                    strict=strict,
                )
            )
        else_state = _apply_branch(state, key, stmt.op, right, take_then=False)
        diagnostics.extend(
            _analyze_block(stmt.else_block, else_state, inference, path, strict)
        )
        if then_exits:
            return diagnostics, else_state
        return diagnostics, _merge_fallthrough(state, else_state)

    fallthrough = _apply_branch(state, key, stmt.op, right, take_then=False)
    if then_exits:
        return diagnostics, fallthrough
    return diagnostics, _merge_fallthrough(state, fallthrough)


def _block_always_exits(block: Block) -> bool:
    for stmt in block.stmts:
        if isinstance(stmt, ExitStmt):
            return True
        if isinstance(stmt, BranchStmt):
            if stmt.else_block:
                if _block_always_exits(stmt.then_block) and _block_always_exits(stmt.else_block):
                    return True
            elif _block_always_exits(stmt.then_block):
                return True
    return False


def _merge_fallthrough(_before: PathState, after: PathState) -> PathState:
    return PathState(terminated=False, facts=dict(after.facts))


def _copy_state(state: PathState) -> PathState:
    return PathState(terminated=state.terminated, facts=dict(state.facts))


def _parse_guard(guard: str) -> tuple[FieldKey, str, str] | None:
    text = guard.strip()
    for op in ("==", "!="):
        if op in text:
            left, right = text.split(op, 1)
            binding, field = parse_field_ref(left.strip())
            return FieldKey(binding=binding, field=field), op, normalize_literal(right.strip())
    return None


def _apply_guard_expr(state: PathState, expr: str) -> tuple[TestResult, PathState]:
    parsed = _parse_guard(expr)
    if parsed is None:
        return TestResult.UNKNOWN, _copy_state(state)
    key, op, right = parsed
    prior = _evaluate_test(state, key, op, right)
    if prior == TestResult.UNSAT:
        return TestResult.UNSAT, _copy_state(state)
    new_state = _copy_state(state)
    if prior == TestResult.SAT:
        _set_fact(new_state, key, op, right)
        return TestResult.SAT, new_state
    _set_fact(new_state, key, op, right)
    return TestResult.UNKNOWN, new_state


def _guard_redundant(state: PathState, expr: str) -> bool:
    parsed = _parse_guard(expr)
    if parsed is None:
        return False
    key, op, right = parsed
    return _evaluate_test(state, key, op, right) == TestResult.SAT


def _evaluate_test(state: PathState, key: FieldKey, op: str, right: str) -> TestResult:
    known = state.facts.get(key)
    if known is None:
        return TestResult.UNKNOWN
    if known.startswith("!="):
        actual_neg = known[2:]
        if op == "==":
            return TestResult.UNSAT if right == actual_neg else TestResult.UNKNOWN
        if op == "!=":
            return TestResult.SAT if right == actual_neg else TestResult.UNKNOWN
    if known == "__nonempty__":
        if op == "!=" and right == "":
            return TestResult.SAT
        if op == "==" and right == "":
            return TestResult.UNSAT
        return TestResult.UNKNOWN
    if op == "==":
        return TestResult.SAT if known == right else TestResult.UNSAT
    if op == "!=":
        return TestResult.SAT if known != right else TestResult.UNSAT
    return TestResult.UNKNOWN


def _apply_branch(
    state: PathState,
    key: FieldKey,
    op: str,
    right: str,
    *,
    take_then: bool,
) -> PathState:
    new_state = _copy_state(state)
    if take_then:
        _set_fact(new_state, key, op, right)
    else:
        if op == "==":
            if right == "false":
                new_state.facts[key] = "true"
            elif right == "true":
                new_state.facts[key] = "false"
            else:
                new_state.facts[key] = f"!={right}"
        elif op == "!=":
            new_state.facts[key] = right
    return new_state


def _set_fact(state: PathState, key: FieldKey, op: str, right: str) -> None:
    if op == "==":
        state.facts[key] = right
    elif op == "!=":
        if right == "":
            state.facts[key] = "__nonempty__"
        elif right == "false":
            state.facts[key] = "true"
        elif right == "true":
            state.facts[key] = "false"
        else:
            state.facts[key] = f"!={right}"
