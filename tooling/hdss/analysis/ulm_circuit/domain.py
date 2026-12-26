from __future__ import annotations

from dataclasses import dataclass, field

from hdss.analysis.ulm_circuit.analyze import analyze_program
from hdss.analysis.ulm_circuit.infer import DomainInference, infer_program, merge_inferences
from hdss.diagnostics import Diagnostic, Severity
from hdss.parse.ulm.ast import UlmProgram


@dataclass
class ParsedDomainGroup:
    domain: str
    programs: list[UlmProgram]


def group_programs_by_domain(programs: list[UlmProgram]) -> list[ParsedDomainGroup]:
    groups: dict[str, list[UlmProgram]] = {}
    for program in programs:
        groups.setdefault(program.domain, []).append(program)
    return [ParsedDomainGroup(domain=k, programs=v) for k, v in sorted(groups.items())]


def analyze_domain_programs(
    programs: list[UlmProgram],
    *,
    strict: bool,
    path: str | None = None,
) -> list[Diagnostic]:
    diagnostics: list[Diagnostic] = []
    for group in group_programs_by_domain(programs):
        inferences = [infer_program(program) for program in group.programs]
        merged = merge_inferences(inferences)
        for program in group.programs:
            diagnostics.extend(
                analyze_program(program, merged_inference=merged, strict=strict)
            )
    return diagnostics


def infer_domain_bindings(programs: list[UlmProgram]) -> dict[str, DomainInference]:
    groups = group_programs_by_domain(programs)
    result: dict[str, DomainInference] = {}
    for group in groups:
        merged = merge_inferences([infer_program(p) for p in group.programs])
        result[group.domain] = merged
    return result
