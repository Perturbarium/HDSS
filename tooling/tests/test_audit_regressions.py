from __future__ import annotations

from pathlib import Path

from typer.testing import CliRunner

from hdss.cli import app
from hdss.diagnostics import Severity
from hdss.lint.cross import lint_cross
from hdss.lint.runner import lint_package
from hdss.manifest.discover import discover_package
from hdss.parse.uio.symbols import UioSymbols
from hdss.parse.ulm.symbols import UlmSymbols
from hdss.symbols.merge import merge_uim_symbols
from hdss.symbols.registry import PackageIndex


def test_xref008_matches_pascal_case_and_snake_case():
    index = PackageIndex(
        ulm=UlmSymbols(
            domain="Test",
            payload_fields={"ChatMessage": {"MessageId", "ThreadId", "SenderId", "Body"}},
        ),
        uio=UioSymbols(
            io_namespace="TestPipe",
            schemas={
                "ChatMessage": [
                    {"name": "message_id", "type": "string"},
                    {"name": "thread_id", "type": "string"},
                    {"name": "sender_id", "type": "string"},
                    {"name": "body", "type": "string"},
                ]
            },
        ),
    )
    diagnostics = lint_cross(index)
    assert not any(d.code == "XREF008" for d in diagnostics)


def test_xref008_still_rejects_unmatched_field():
    index = PackageIndex(
        ulm=UlmSymbols(
            domain="Test",
            payload_fields={"ChatMessage": {"NonExistentField"}},
        ),
        uio=UioSymbols(
            io_namespace="TestPipe",
            schemas={"ChatMessage": [{"name": "message_id", "type": "string"}]},
        ),
    )
    diagnostics = lint_cross(index)
    assert any(d.code == "XREF008" and d.severity == Severity.ERROR for d in diagnostics)


def test_merge_uim_symbols_covers_all_web_chat_surfaces(fixture_path: Path):
    package, diags = discover_package(fixture_path)
    assert package is not None
    assert not [d for d in diags if d.severity == Severity.ERROR]
    assert len(package.uim_files) > 1

    merged = merge_uim_symbols(package)
    assert merged is not None
    # Verify symbols from multiple .uim files are combined (not just first or last)
    assert len(merged.regions) >= len(package.uim_files)
    assert merged.slots
    assert merged.events
    assert merged.affordances
    assert merged.guards


def test_lint_package_checks_non_last_uim_file(tmp_path: Path):
    (tmp_path / "logic").mkdir()
    (tmp_path / "io").mkdir()
    (tmp_path / "interface").mkdir()

    (tmp_path / "logic" / "app.ulm").write_text(
        "<Domain:App>\n"
        "[ClientEvent:Ok] -> {\n"
        "    ? .ready == true\n"
        "} => {\n"
        "    ! <Service:Store>.Save(.ready)\n"
        "}\n",
        encoding="utf-8",
    )
    (tmp_path / "io" / "app.uio").write_text(
        "<IO:AppPipe>\n"
        "@Channel(type: network)\n"
        "::0x01 $Ping { ok: bool }\n",
        encoding="utf-8",
    )
    # First UIM file references an undeclared event — must NOT be shadowed by second file.
    (tmp_path / "interface" / "a_first.uim").write_text(
        "<Surface:First>\n"
        "[Region:RootA] > Stack(V) {\n"
        '    &bad !PrimaryAction(on: [ClientEvent:Missing]) "Go"\n'
        "}\n",
        encoding="utf-8",
    )
    (tmp_path / "interface" / "z_last.uim").write_text(
        "<Surface:Last>\n"
        "[Region:RootZ] > Stack(V) {\n"
        '    &good !PrimaryAction(on: [ClientEvent:Ok]) "Go"\n'
        "}\n",
        encoding="utf-8",
    )
    (tmp_path / "presentation.yaml").write_text(
        "presentation_tokens:\n"
        "  primary: '#000'\n",
        encoding="utf-8",
    )

    diagnostics = lint_package(tmp_path, check_anchors=False)
    assert any(
        d.code == "XREF004" and "Missing" in d.message for d in diagnostics
    ), diagnostics


def test_cli_lint_and_verify_smoke(fixture_path: Path):
    runner = CliRunner()

    res_lint = runner.invoke(app, ["lint", str(fixture_path)])
    assert res_lint.exit_code == 0, res_lint.output

    res_verify = runner.invoke(app, ["verify", str(fixture_path / "web_chat.aio")])
    assert res_verify.exit_code == 0, res_verify.output

    res_verify_min = runner.invoke(
        app,
        [
            "verify",
            str(fixture_path / "web_chat.min.aio"),
            "--map",
            str(fixture_path / "web_chat.map"),
        ],
    )
    assert res_verify_min.exit_code == 0, res_verify_min.output

    res_json = runner.invoke(app, ["lint", str(fixture_path), "--format", "json"])
    assert res_json.exit_code == 0, res_json.output
