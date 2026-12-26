from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from hdss.parse.common import ParseError, SourceSpan

DOMAIN_RE = re.compile(r"^<Domain:(?P<name>[A-Za-z_][A-Za-z0-9_]*)>")
EVENT_HEADER_RE = re.compile(
    r"^\[(?P<kind>ClientEvent|ServerEvent|Event):(?P<name>[A-Za-z_][A-Za-z0-9_]*)\]\s*->"
)
GUARD_LINE_RE = re.compile(r"^\?\s+(?P<expr>.+)$")
MUTATION_LINE_RE = re.compile(r"^!\s+(?P<body>.+)$")
BINDING_ARROW_RE = re.compile(r"->\s*\$(?P<binding>[A-Za-z_][A-Za-z0-9_]*)")
EXIT_RE = re.compile(r"^exit\s*$")
BRANCH_HEAD_RE = re.compile(
    r"^(?P<left>[\$\.][\w.]+)\s*(?P<op>==|!=)\s*(?P<right>.+?)\s*\{\s*$"
)
SERVICE_QUERY_RE = re.compile(
    r"^<Service:(?P<service>[A-Za-z_][A-Za-z0-9_]*)>\.(?P<method>[A-Za-z_][A-Za-z0-9_]*)\((?P<args>[^)]*)\)"
)


@dataclass
class Expr:
    raw: str
    span: SourceSpan


@dataclass
class GuardStmt:
    expr: Expr
    span: SourceSpan


@dataclass
class BindingStmt:
    service: str
    method: str
    args: str
    binding: str
    span: SourceSpan


@dataclass
class MutationStmt:
    body: str
    binding: str | None
    span: SourceSpan


@dataclass
class ExitStmt:
    span: SourceSpan


@dataclass
class BranchStmt:
    left: str
    op: str
    right: str
    then_block: Block
    else_block: Block | None
    span: SourceSpan


@dataclass
class Block:
    stmts: list[Any] = field(default_factory=list)
    span: SourceSpan | None = None


@dataclass
class EventHandler:
    kind: str
    name: str
    pre_guards: list[GuardStmt | BindingStmt]
    body: Block
    span: SourceSpan


@dataclass
class UlmProgram:
    domain: str
    events: list[EventHandler] = field(default_factory=list)
    path: str | None = None
    source: str = ""


def parse_ulm_ast(source: str, path: str | None = None) -> UlmProgram:
    lines = source.splitlines()
    domain = ""
    domain_line = 1
    for i, line in enumerate(lines, start=1):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        match = DOMAIN_RE.match(stripped)
        if match:
            domain = match.group("name")
            domain_line = i
            break
    if not domain:
        raise ParseError("Missing <Domain:...> declaration", path=path, line=1)

    program = UlmProgram(domain=domain, path=path, source=source)
    i = 0
    while i < len(lines):
        stripped = lines[i].strip()
        if not stripped or stripped.startswith("#"):
            i += 1
            continue
        event_match = EVENT_HEADER_RE.match(stripped)
        if event_match:
            event, next_i = _parse_event(lines, i, path)
            program.events.append(event)
            i = next_i
            continue
        if DOMAIN_RE.match(stripped):
            i += 1
            continue
        raise ParseError(f"Unexpected top-level statement: {stripped}", path=path, line=i + 1)
    return program


def _span(line: int, col: int = 1, end_line: int | None = None) -> SourceSpan:
    return SourceSpan(line=line, col=col, end_line=end_line or line)


def _find_matching_brace(lines: list[str], start: int) -> int:
    depth = max(1, lines[start].count("{") - lines[start].count("}"))
    for i in range(start + 1, len(lines)):
        depth += lines[i].count("{") - lines[i].count("}")
        if depth <= 0:
            return i
    raise ParseError("Unclosed block", line=start + 1)


def _parse_event(lines: list[str], start: int, path: str | None) -> tuple[EventHandler, int]:
    header = lines[start].strip()
    match = EVENT_HEADER_RE.match(header)
    if not match:
        raise ParseError("Invalid event header", path=path, line=start + 1)

    if "{" not in header:
        raise ParseError("Event missing pre-guard block", path=path, line=start + 1)

    arrow_idx: int | None = None
    scan = start
    while scan < len(lines):
        if "=>" in lines[scan]:
            arrow_idx = scan
            break
        scan += 1
    if arrow_idx is None:
        raise ParseError("Event missing => transition", path=path, line=start + 1)

    pre_inner_start = start + 1
    pre_inner_end = arrow_idx - 1
    pre_guards = _parse_pre_guards(lines, pre_inner_start, pre_inner_end, path)

    body_open = arrow_idx
    while body_open < len(lines) and "{" not in lines[body_open].split("=>", 1)[-1]:
        body_open += 1
    if body_open >= len(lines):
        raise ParseError("Event missing body block", path=path, line=arrow_idx + 1)

    body_close = _find_matching_brace(lines, body_open)
    body_inner_start = body_open + 1
    body_inner_end = body_close - 1
    body = _parse_block(lines, body_inner_start, body_inner_end, path)

    event = EventHandler(
        kind=match.group("kind"),
        name=match.group("name"),
        pre_guards=pre_guards,
        body=body,
        span=_span(start + 1, end_line=body_close + 1),
    )
    return event, body_close + 1


def _parse_pre_guards(
    lines: list[str],
    start: int,
    end: int,
    path: str | None,
) -> list[GuardStmt | BindingStmt]:
    stmts: list[GuardStmt | BindingStmt] = []
    for i in range(start, end + 1):
        line = lines[i].strip()
        if not line or line.startswith("#"):
            continue
        guard_match = GUARD_LINE_RE.match(line)
        if not guard_match:
            raise ParseError(f"Expected guard in event pre-block: {line}", path=path, line=i + 1)
        expr_text = guard_match.group("expr").strip()
        binding_match = BINDING_ARROW_RE.search(expr_text)
        service_match = SERVICE_QUERY_RE.match(expr_text.split("->", 1)[0].strip())
        if binding_match and service_match:
            stmts.append(
                BindingStmt(
                    service=service_match.group("service"),
                    method=service_match.group("method"),
                    args=service_match.group("args"),
                    binding=binding_match.group("binding"),
                    span=_span(i + 1),
                )
            )
        else:
            stmts.append(
                GuardStmt(expr=Expr(raw=expr_text, span=_span(i + 1)), span=_span(i + 1))
            )
    return stmts


def _parse_block(lines: list[str], start: int, end: int, path: str | None) -> Block:
    block = Block(span=_span(start, end_line=max(start, end)))
    i = start
    while i <= end:
        line = lines[i].strip()
        if not line or line.startswith("#"):
            i += 1
            continue
        if EXIT_RE.match(line):
            block.stmts.append(ExitStmt(span=_span(i + 1)))
            i += 1
            continue
        guard_match = GUARD_LINE_RE.match(line)
        if guard_match:
            expr_text = guard_match.group("expr").strip()
            binding_match = BINDING_ARROW_RE.search(expr_text)
            service_match = SERVICE_QUERY_RE.match(expr_text.split("->", 1)[0].strip())
            if binding_match and service_match:
                block.stmts.append(
                    BindingStmt(
                        service=service_match.group("service"),
                        method=service_match.group("method"),
                        args=service_match.group("args"),
                        binding=binding_match.group("binding"),
                        span=_span(i + 1),
                    )
                )
            else:
                block.stmts.append(
                    GuardStmt(expr=Expr(raw=expr_text, span=_span(i + 1)), span=_span(i + 1))
                )
            i += 1
            continue
        mutation_match = MUTATION_LINE_RE.match(line)
        if mutation_match:
            body = mutation_match.group("body").strip()
            bind = None
            bind_match = BINDING_ARROW_RE.search(body)
            if bind_match:
                bind = bind_match.group("binding")
            block.stmts.append(MutationStmt(body=body, binding=bind, span=_span(i + 1)))
            i += 1
            continue
        branch_match = BRANCH_HEAD_RE.match(line)
        if branch_match:
            then_inner_start = i + 1
            depth = 1
            then_inner_end = i
            else_block = None
            next_i = i + 1
            while next_i <= end and depth > 0:
                current = lines[next_i]
                if depth == 1 and re.search(r"\}\s*~\s*\{", current):
                    then_inner_end = next_i - 1
                    else_close = _find_matching_brace(lines, next_i)
                    else_inner_start = next_i + 1
                    else_inner_end = else_close - 1
                    else_block = _parse_block(lines, else_inner_start, else_inner_end, path)
                    next_i = else_close + 1
                    depth = 0
                    break
                depth += current.count("{") - current.count("}")
                if depth == 0:
                    then_inner_end = next_i - 1
                    next_i += 1
                    break
                next_i += 1
            if depth != 0:
                raise ParseError("Unclosed branch block", path=path, line=i + 1)
            then_block = _parse_block(lines, then_inner_start, then_inner_end, path)
            block.stmts.append(
                BranchStmt(
                    left=branch_match.group("left"),
                    op=branch_match.group("op"),
                    right=branch_match.group("right").strip(),
                    then_block=then_block,
                    else_block=else_block,
                    span=_span(i + 1, end_line=next_i),
                )
            )
            i = next_i
            continue
        raise ParseError(f"Unexpected statement in block: {line}", path=path, line=i + 1)
    return block
