from __future__ import annotations

from hdss.analysis.ulm_circuit.analyze import analyze_program
from hdss.diagnostics import Severity, exit_code
from hdss.lint.runner import lint_package
from hdss.lint.ulm_circuit import lint_ulm_circuit
from hdss.manifest.discover import discover_package
from hdss.parse.ulm.ast import parse_ulm_ast


def _ulm(*lines: str) -> str:
    body = "\n".join(lines)
    return f"<Domain:TestDomain>\n{body}\n"


def test_parse_web_chat_ast(fixture_path):
    source = (fixture_path / "logic" / "web_chat.ulm").read_text()
    program = parse_ulm_ast(source, path="web_chat.ulm")
    assert program.domain == "WebChatSystem"
    assert len(program.events) >= 4


def test_web_chat_circuit_clean(fixture_path):
    source = (fixture_path / "logic" / "web_chat.ulm").read_text()
    program = parse_ulm_ast(source, path="web_chat.ulm")
    diagnostics = analyze_program(program, strict=False)
    proven = [d for d in diagnostics if d.code in {"ULM010", "ULM011", "ULM012", "ULM013", "ULM014"}]
    assert proven == []


def test_unreachable_after_exit_ulm010():
    source = _ulm(
        "[ServerEvent:DeadCode] -> {",
        "    ? .ok == true",
        "} => {",
        "    $flag == true {",
        "        exit",
        "        ! <Service:Database>.Update()",
        "    }",
        "}",
    )
    program = parse_ulm_ast(source)
    diagnostics = analyze_program(program, strict=False)
    assert any(d.code == "ULM010" for d in diagnostics)


def test_contradictory_branch_ulm011():
    source = _ulm(
        "[ServerEvent:BadBranch] -> {",
        "    ? .ready == true",
        "} => {",
        "    $ready == true {",
        "        ! <Service:Database>.One()",
        "    }",
        "    $ready == true {",
        "        ! <Service:Database>.Two()",
        "    }",
        "}",
    )
    program = parse_ulm_ast(source)
    diagnostics = analyze_program(program, strict=False)
    assert any(d.code == "ULM011" for d in diagnostics)


def test_always_false_entry_guard_ulm012():
    source = _ulm(
        "[ClientEvent:BadEntry] -> {",
        '    ? .username != ""',
        '    ? .username == ""',
        "} => {",
        "    ! <IO:ClientEgress>.Send()",
        "}",
    )
    program = parse_ulm_ast(source)
    diagnostics = analyze_program(program, strict=False)
    assert any(d.code == "ULM012" for d in diagnostics)


def test_redundant_guard_ulm013():
    source = _ulm(
        "[ServerEvent:RedundantGuard] -> {",
        "    ? .flag == true",
        "} => {",
        "    ? .flag == true",
        "    ! <Service:Database>.Update()",
        "}",
    )
    program = parse_ulm_ast(source)
    loose = analyze_program(program, strict=False)
    strict = analyze_program(program, strict=True)
    loose013 = next(d for d in loose if d.code == "ULM013")
    strict013 = next(d for d in strict if d.code == "ULM013")
    assert loose013.severity == Severity.WARNING
    assert strict013.severity == Severity.ERROR


def test_dead_fallback_always_true_ulm014():
    source = _ulm(
        "[ServerEvent:DeadElseAlwaysTrue] -> {",
        "    ? .x == true",
        "} => {",
        "    .x == true {",
        "        ! <Service:Database>.Then()",
        "    } ~ {",
        "        ! <Service:Database>.Else()",
        "    }",
        "}",
    )
    program = parse_ulm_ast(source)
    diagnostics = analyze_program(program, strict=False)
    assert any(
        d.code == "ULM014" and "always true" in d.message for d in diagnostics
    )


def test_dead_fallback_never_false_ulm014():
    source = _ulm(
        "[ServerEvent:DeadElseNeverFalse] -> {",
        "    ? .x == true",
        "} => {",
        "    .x == false {",
        "        ! <Service:Database>.Then()",
        "    } ~ {",
        "        ! <Service:Database>.Else()",
        "    }",
        "}",
    )
    program = parse_ulm_ast(source)
    diagnostics = analyze_program(program, strict=False)
    assert any(
        d.code == "ULM014" and "never false" in d.message for d in diagnostics
    )


def test_cross_file_opaque_without_merge_ulm015(tmp_path):
    pkg_root = tmp_path / "pkg"
    logic_dir = pkg_root / "logic"
    logic_dir.mkdir(parents=True)
    opaque_body = _ulm(
        "[ServerEvent:OpaqueOnly] -> {",
        "    ? .ok == true",
        "} => {",
        "    ? <Service:Database>.Fetch(.id) -> $record",
        "    ! <IO:ServerEgress>.Send($record)",
        "}",
    )
    (logic_dir / "a.ulm").write_text(opaque_body)
    (logic_dir / "b.ulm").write_text(opaque_body.replace("OpaqueOnly", "OpaqueOnlyB"))
    package, _ = discover_package(pkg_root)
    diagnostics = lint_ulm_circuit(package, strict=False)
    ulm015 = [d for d in diagnostics if d.code == "ULM015"]
    assert len(ulm015) >= 2


def test_opaque_query_binding_ulm015():
    source = _ulm(
        "[ServerEvent:Opaque] -> {",
        "    ? .ok == true",
        "} => {",
        "    ? <Service:Database>.Fetch(.id) -> $record",
        "    ! <IO:ServerEgress>.Send($record)",
        "}",
    )
    program = parse_ulm_ast(source)
    diagnostics = analyze_program(program, strict=False)
    assert any(d.code == "ULM015" and d.severity == Severity.WARNING for d in diagnostics)


def test_strict_promotes_proven_findings():
    source = _ulm(
        "[ServerEvent:DeadCode] -> {",
        "    ? .ok == true",
        "} => {",
        "    $flag == true {",
        "        exit",
        "        ! <Service:Database>.Update()",
        "    }",
        "}",
    )
    program = parse_ulm_ast(source)
    loose = analyze_program(program, strict=False)
    strict = analyze_program(program, strict=True)
    loose010 = next(d for d in loose if d.code == "ULM010")
    strict010 = next(d for d in strict if d.code == "ULM010")
    assert loose010.severity == Severity.WARNING
    assert strict010.severity == Severity.ERROR


def test_cross_file_domain_merge_suppresses_ulm015(tmp_path):
    pkg_root = tmp_path / "pkg"
    logic_dir = pkg_root / "logic"
    logic_dir.mkdir(parents=True)
    (logic_dir / "a.ulm").write_text(
        _ulm(
            "[ServerEvent:LearnShape] -> {",
            "    ? .ok == true",
            "} => {",
            "    ? <Service:Database>.Fetch(.id) -> $record",
            "    $record.known == true {",
            "        ! <Service:Database>.Mark($record)",
            "    }",
            "}",
        )
    )
    (logic_dir / "b.ulm").write_text(
        _ulm(
            "[ServerEvent:OpaqueUse] -> {",
            "    ? .ok == true",
            "} => {",
            "    ? <Service:Database>.Fetch(.id) -> $record",
            "    ! <IO:ServerEgress>.Send($record)",
            "}",
        )
    )
    package, _ = discover_package(pkg_root)
    diagnostics = lint_ulm_circuit(package, strict=False)
    assert not any(d.code == "ULM015" for d in diagnostics)


def test_lint_package_strict_flag(fixture_path):
    diagnostics = lint_package(fixture_path, check_anchors=False, strict=False)
    assert exit_code(diagnostics) == 0
