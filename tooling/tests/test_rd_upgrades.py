from __future__ import annotations

from pathlib import Path

from hdss.aio.pack import pack_package
from hdss.aio.verify import verify_package
from hdss.diagnostics import Severity
from hdss.lint.runner import lint_package
from hdss.lint.uio import lint_uio, parse_uio_file
from hdss.lint.ulm import lint_ulm, parse_ulm_file
from hdss.parse.ulm.ast import parse_ulm_ast
from hdss.analysis.ulm_circuit.analyze import analyze_program


def test_ulm003_ignores_strings_comments_and_flags_compound_ops_as_ulm004():
    src_with_string_amp = """\
<Domain:Payments>

[Event:Notify] -> {
    ? .msg != ""
} => {
    # &comment_slot should be ignored
    ! <IO:Out>.Emit([Payload:Notice(Text: "Tom & Jerry :: v1")])
}
"""
    ulm, parse_diags = parse_ulm_file(src_with_string_amp, "logic/payments.ulm")
    assert ulm is not None
    assert not parse_diags
    diags = lint_ulm(ulm)
    assert not any(d.code in {"ULM003", "ULM004"} for d in diags)

    src_with_compound = """\
<Domain:Kanban>

[Event:MoveCard] -> {
    ? .wip_limit > 0 && .card_count >= .wip_limit
} => {
    ! <IO:Out>.Emit([Payload:Rejected(Reason: "wip")])
}
"""
    ulm2, parse_diags2 = parse_ulm_file(src_with_compound, "logic/kanban.ulm")
    assert ulm2 is not None
    assert not parse_diags2
    diags2 = lint_ulm(ulm2)
    assert not any(d.code == "ULM003" for d in diags2)
    ulm004 = [d for d in diags2 if d.code == "ULM004"]
    assert len(ulm004) == 1
    assert ulm004[0].hint and "separate '?'" in ulm004[0].hint

    src_with_slot = """\
<Domain:Bad>

[Event:Click] -> {
    ? .ok == true
} => {
    &header_slot
}
"""
    ulm3, parse_diags3 = parse_ulm_file(src_with_slot, "logic/bad.ulm")
    assert ulm3 is None
    assert any(d.code == "ULM000" and d.hint for d in parse_diags3)


def test_ulm_const_enum_and_enum_variant_validation():
    src = """\
<Domain:CircuitBreaker>

const {
    MAX_FAILURES = 5
    COOLDOWN_SEC = 30.0
}
const RETRY_LIMIT = 3

enum CircuitState {
    Closed
    Open
    HalfOpen
}

[Event:OnProbe] -> {
    ? .failures >= MAX_FAILURES
} => {
    ! <IO:Out>.Emit([Payload:StateUpdate(State: <CircuitState:HalfOpen>)])
}
"""
    ulm, parse_diags = parse_ulm_file(src, "logic/cb.ulm")
    assert ulm is not None
    assert not parse_diags
    assert ulm.constants == {"MAX_FAILURES": "5", "COOLDOWN_SEC": "30.0", "RETRY_LIMIT": "3"}
    assert ulm.enums == {"CircuitState": {"Closed", "Open", "HalfOpen"}}
    assert {"Closed", "Open", "HalfOpen"} <= ulm.entities
    assert not lint_ulm(ulm)

    bad_enum_src = src.replace("<CircuitState:HalfOpen>", "<CircuitState:HalfOpn>")
    ulm_bad, _ = parse_ulm_file(bad_enum_src, "logic/cb.ulm")
    assert ulm_bad is not None
    diags = lint_ulm(ulm_bad)
    ulm005 = [d for d in diags if d.code == "ULM005"]
    assert len(ulm005) == 1
    assert "HalfOpn" in ulm005[0].message
    assert ulm005[0].hint is not None


def test_ulm_numeric_comparisons_and_circuit_analysis():
    src = """\
<Domain:DroneGeofence>

const {
    LOW_BATTERY_PCT = 15.0
}

[Event:OnTelemetry] -> {
    ? .battery_pct <= LOW_BATTERY_PCT
} => {
    .battery_pct > 15.0 {
        ! <IO:Out>.Emit([Payload:Status(State: <Mode:Nominal>)])
        exit
    }
    ! <IO:Out>.Emit([Payload:Status(State: <Mode:ReturnHome>)])
}
"""
    program = parse_ulm_ast(src, path="logic/drone.ulm")
    assert program.constants["LOW_BATTERY_PCT"] == "15.0"
    diags = analyze_program(program, strict=True)
    assert any(d.code == "ULM011" and d.severity == Severity.ERROR for d in diags)

    symbolic_src = """\
<Domain:Kanban>

[Event:MoveCard] -> {
    ? .card_id != ""
} => {
    ? <Service:Board>.GetColumn(.col_id) -> $col
    $col.card_count >= $col.wip_limit {
        ! <IO:Out>.Emit([Payload:Rejected(Reason: "wip")])
        exit
    }
    ! <IO:Out>.Emit([Payload:Moved(Card: .card_id)])
}
"""
    sym_program = parse_ulm_ast(symbolic_src, path="logic/kanban.ulm")
    sym_diags = analyze_program(sym_program, strict=True)
    assert not sym_diags


def test_ulm_flexible_fallback_scoping():
    src = """\
<Domain:ColdChain>

[Event:OnReading] -> {
    ? .temp_c != ""
} => {
    .temp_c < 2.0 {
        ! <IO:Out>.Emit([Payload:Alert(Level: <Alert:Cold>)])
        exit
    }
    ~ {
        ! <IO:Out>.Emit([Payload:Alert(Level: <Alert:Nominal>)])
    }
} ~ {
    ! <IO:Out>.Emit([Payload:Alert(Level: <Alert:SensorError>)])
}
"""
    program = parse_ulm_ast(src, path="logic/cold.ulm")
    assert len(program.events) == 1
    assert program.events[0].fallback is not None
    diags = analyze_program(program, strict=True)
    assert not diags


def test_uio009_strict_unused_frame_warning_and_library_exemption():
    network_uio = """\
<IO:PaymentPipe>
@Channel(type: network)

::auth_req    $AuthReq    { amount: int32 }
::capture_req $CaptureReq { tx_id: string }

[Ingress: Api] -> {
    ::auth_req -> [ServerEvent:OnAuth]
}
"""
    uio, parse_diags = parse_uio_file(network_uio, "io/payment.uio")
    assert uio is not None
    assert not parse_diags
    assert not any(d.code == "UIO009" for d in lint_uio(uio, strict=False))
    strict_diags = lint_uio(uio, strict=True)
    uio009 = [d for d in strict_diags if d.code == "UIO009"]
    assert len(uio009) == 1
    assert "::capture_req" in uio009[0].message
    assert uio009[0].severity == Severity.WARNING
    assert uio009[0].hint is not None

    library_uio = network_uio.replace("@Channel(type: network)", "@Channel(type: library)")
    lib_parsed, _ = parse_uio_file(library_uio, "io/lib.uio")
    assert lib_parsed is not None
    assert not any(d.code == "UIO009" for d in lint_uio(lib_parsed, strict=True))


def test_actionable_hints_on_ulm000_and_uio000():
    bare_payload_ulm = """\
<Domain:Demo>

[Event:Ping] -> {
    ? .id != ""
} => {
    [Payload:Pong(Id: .id)]
}
"""
    try:
        parse_ulm_ast(bare_payload_ulm, path="logic/demo.ulm")
        assert False, "Expected ParseError"
    except Exception as exc:
        assert exc.hint and "! <IO:Egress>.Emit" in exc.hint

    no_comma_uio = """\
<IO:BadPipe>
@Channel(type: network)

::ping $Ping {
    id: string
    ts: int32
}
"""
    uio, diags = parse_uio_file(no_comma_uio, "io/bad.uio")
    assert uio is None
    assert len(diags) == 1
    assert diags[0].code == "UIO000"
    assert diags[0].line is not None
    assert diags[0].hint and "commas" in diags[0].hint


def test_end_to_end_pack_and_verify_with_new_ulm_features(tmp_path: Path):
    (tmp_path / "logic").mkdir()
    (tmp_path / "io").mkdir()
    (tmp_path / "interface").mkdir()

    (tmp_path / "logic" / "monitor.ulm").write_text(
        """\
<Domain:ColdChain>

const {
    MIN_TEMP_C = 2.0
    MAX_TEMP_C = 8.0
}

enum AlertState {
    Nominal
    Excursion
}

[ServerEvent:OnTempSample] -> {
    ? .sensor_id != ""
} => {
    .temp_c < MIN_TEMP_C {
        ! <IO:Alerts>.Emit([Payload:TempAlert(Sensor: .sensor_id, State: <AlertState:Excursion>)])
        exit
    }
    .temp_c > MAX_TEMP_C {
        ! <IO:Alerts>.Emit([Payload:TempAlert(Sensor: .sensor_id, State: <AlertState:Excursion>)])
        exit
    }
    ! <IO:Alerts>.Emit([Payload:TempAlert(Sensor: .sensor_id, State: <AlertState:Nominal>)])
} ~ {
    ! <IO:Alerts>.Emit([Payload:TempAlert(Sensor: .sensor_id, State: <AlertState:Excursion>)])
}
""",
        encoding="utf-8",
    )
    (tmp_path / "io" / "telemetry.uio").write_text(
        """\
<IO:ColdChainPipe>
@Channel(type: network)

::temp_sample $TempSample { sensor_id: string, temp_c: float }
::temp_alert  $TempAlert  { sensor_id: string, state: string }

[Ingress: Telemetry] -> {
    ::temp_sample -> [ServerEvent:OnTempSample]
}

[Egress: Alerts] -> {
    [Payload:TempAlert] -> ::temp_alert
}
""",
        encoding="utf-8",
    )
    (tmp_path / "interface" / "ops.uim").write_text(
        """\
<Surface:OpsMonitor>

[Region:Main] > Stack(gap: $space.md) {
    &status_banner = [State:Banner(bind: <Domain:ColdChain>, guard: <AlertState:Excursion>)]
}
""",
        encoding="utf-8",
    )
    (tmp_path / "presentation.yaml").write_text(
        """\
presentation_tokens:
  space:
    md: 16px
""",
        encoding="utf-8",
    )

    lint_diags = lint_package(tmp_path, strict=True)
    assert not lint_diags

    prefix = tmp_path / "out" / "cold_chain"
    pack_diags = pack_package(tmp_path, output=prefix, package_id="urn:hdss:test:cold-chain@0.6.0")
    assert not pack_diags

    verify_aio = verify_package(Path(f"{prefix}.aio"))
    assert not verify_aio

    verify_min = verify_package(Path(f"{prefix}.min.aio"), map_path=Path(f"{prefix}.map"))
    assert not verify_min
