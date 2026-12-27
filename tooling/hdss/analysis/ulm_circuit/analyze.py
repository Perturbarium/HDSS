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


@dataclass(frozen=True)
class NumericBound:
    low: float | None = None
    low_inc: bool = True
    high: float | None = None
    high_inc: bool = True
    excluded: frozenset[float] = field(default_factory=frozenset)

    def is_empty(self) -> bool:
        if self.low is not None and self.high is not None:
            if self.low > self.high:
                return True
            if self.low == self.high:
                if not (self.low_inc and self.high_inc):
                    return True
                if self.low in self.excluded:
                    return True
        return False

    def intersect(self, op: str, val: float) -> "NumericBound":
        low, low_inc = self.low, self.low_inc
        high, high_inc = self.high, self.high_inc
        excluded = set(self.excluded)

        if op == "==":
            if low is None or val > low:
                low, low_inc = val, True
            elif val == low:
                low_inc = low_inc and True
            if high is None or val < high:
                high, high_inc = val, True
            elif val == high:
                high_inc = high_inc and True
        elif op == "!=":
            excluded.add(val)
        elif op == "<":
            if high is None or val < high:
                high, high_inc = val, False
            elif val == high:
                high_inc = False
        elif op == "<=":
            if high is None or val < high:
                high, high_inc = val, True
        elif op == ">":
            if low is None or val > low:
                low, low_inc = val, False
            elif val == low:
                low_inc = False
        elif op == ">=":
            if low is None or val > low:
                low, low_inc = val, True

        return NumericBound(
            low=low,
            low_inc=low_inc,
            high=high,
            high_inc=high_inc,
            excluded=frozenset(excluded),
        )

    def implies(self, op: str, val: float) -> bool:
        if op == "==":
            return (
                self.low is not None
                and self.high is not None
                and self.low == self.high == val
                and self.low_inc
                and self.high_inc
                and val not in self.excluded
            )
        if op == "!=":
            if val in self.excluded:
                return True
            if self.high is not None and (val > self.high or (val == self.high and not self.high_inc)):
                return True
            if self.low is not None and (val < self.low or (val == self.low and not self.low_inc)):
                return True
            return False
        if op == "<":
            return self.high is not None and (
                self.high < val or (self.high == val and not self.high_inc)
            )
        if op == "<=":
            return self.high is not None and self.high <= val
        if op == ">":
            return self.low is not None and (
                self.low > val or (self.low == val and not self.low_inc)
            )
        if op == ">=":
            return self.low is not None and self.low >= val
        return False


def _try_float(value: str) -> float | None:
    try:
        return float(value)
    except ValueError:
        return None


_NEGATED_OP = {
    "==": "!=",
    "!=": "==",
    "<": ">=",
    "<=": ">",
    ">": "<=",
    ">=": "<",
}


@dataclass
class PathState:
    terminated: bool = False
    facts: dict[FieldKey, str] = field(default_factory=dict)
    bounds: dict[FieldKey, NumericBound] = field(default_factory=dict)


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
    constants = program.constants

    for event in program.events:
        pre_diags, entry_state = _analyze_event_pre(event, path, strict, constants)
        diagnostics.extend(pre_diags)
        if any(d.code == "ULM012" for d in pre_diags):
            continue
        diagnostics.extend(
            _analyze_block(event.body, entry_state, inference, path, strict, constants)
        )
        if event.fallback:
            diagnostics.extend(
                _analyze_block(event.fallback, PathState(), inference, path, strict, constants)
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


def _resolve_constant(raw: str, constants: dict[str, str] | None) -> str:
    stripped = raw.strip()
    if constants and stripped in constants:
        return normalize_literal(constants[stripped])
    return normalize_literal(stripped)


def _analyze_event_pre(
    event: EventHandler,
    path: str | None,
    strict: bool,
    constants: dict[str, str] | None = None,
) -> tuple[list[Diagnostic], PathState]:
    diagnostics: list[Diagnostic] = []
    state = PathState()
    for guard in event.pre_guards:
        if isinstance(guard, GuardStmt):
            result, new_state = _apply_guard_expr(state, guard.expr.raw, constants)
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
            if result == TestResult.SAT and _guard_redundant(state, guard.expr.raw, constants):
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
    constants: dict[str, str] | None = None,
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
            result, new_state = _apply_guard_expr(current, stmt.expr.raw, constants)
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
            elif result == TestResult.SAT and _guard_redundant(current, stmt.expr.raw, constants):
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
                stmt, current, inference, path, strict, constants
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
    constants: dict[str, str] | None = None,
) -> tuple[list[Diagnostic], PathState]:
    diagnostics: list[Diagnostic] = []
    binding, field = parse_field_ref(stmt.left)
    key = FieldKey(binding=binding, field=field)
    right = _resolve_constant(stmt.right, constants)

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
                _analyze_block(stmt.else_block, state, inference, path, strict, constants)
            )
            return diagnostics, state
        return diagnostics, _apply_branch(state, key, stmt.op, right, take_then=False)

    then_state = _apply_branch(state, key, stmt.op, right, take_then=True)
    diagnostics.extend(
        _analyze_block(stmt.then_block, then_state, inference, path, strict, constants)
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
            _analyze_block(stmt.else_block, else_state, inference, path, strict, constants)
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
    return PathState(terminated=False, facts=dict(after.facts), bounds=dict(after.bounds))


def _copy_state(state: PathState) -> PathState:
    return PathState(
        terminated=state.terminated,
        facts=dict(state.facts),
        bounds=dict(state.bounds),
    )


def _parse_guard(
    guard: str,
    constants: dict[str, str] | None = None,
) -> tuple[FieldKey, str, str] | None:
    text = guard.strip()
    for op in ("<=", ">=", "==", "!=", "<", ">"):
        if op in text:
            left, right = text.split(op, 1)
            binding, field = parse_field_ref(left.strip())
            return FieldKey(binding=binding, field=field), op, _resolve_constant(right, constants)
    return None


def _apply_guard_expr(
    state: PathState,
    expr: str,
    constants: dict[str, str] | None = None,
) -> tuple[TestResult, PathState]:
    parsed = _parse_guard(expr, constants)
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


def _guard_redundant(
    state: PathState,
    expr: str,
    constants: dict[str, str] | None = None,
) -> bool:
    parsed = _parse_guard(expr, constants)
    if parsed is None:
        return False
    key, op, right = parsed
    return _evaluate_test(state, key, op, right) == TestResult.SAT


def _evaluate_test(state: PathState, key: FieldKey, op: str, right: str) -> TestResult:
    num = _try_float(right)
    if num is not None:
        bound = state.bounds.get(key)
        if bound is not None:
            if bound.implies(op, num):
                return TestResult.SAT
            if bound.intersect(op, num).is_empty():
                return TestResult.UNSAT
            return TestResult.UNKNOWN

    if op in ("<", "<=", ">", ">="):
        return TestResult.UNKNOWN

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
    effective_op = op if take_then else _NEGATED_OP.get(op, op)
    _set_fact(new_state, key, effective_op, right)
    return new_state


def _set_fact(state: PathState, key: FieldKey, op: str, right: str) -> None:
    num = _try_float(right)
    if num is not None:
        prev = state.bounds.get(key, NumericBound())
        state.bounds[key] = prev.intersect(op, num)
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
