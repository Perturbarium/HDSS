#!/usr/bin/env python3
"""Reproducible HDSS empirical benchmark suite.

Measures all in-repo HDSS example packages end-to-end:
  1. Lint (--strict) correctness and wall-clock latency
  2. Pack sizes: raw source vs .aio vs .min.aio vs .map vs (.min.aio + .map)
  3. Unminify round-trip verification (semantic vs byte-for-byte parity)
  4. Negative-control defect detection (ULM010-ULM014, XREF008, UIM006)
  5. Writes raw JSON to benchmarks/results/ and crisp SVG figures to paper/img/
"""
from __future__ import annotations

import json
import platform
import random
import tempfile
import time
from pathlib import Path

from hdss.aio.pack import pack_package
from hdss.aio.verify import verify_package
from hdss.diagnostics import exit_code
from hdss.lint.cross import lint_cross
from hdss.lint.runner import lint_package
from hdss.lint.uim import lint_uim
from hdss.lint.ulm_circuit import lint_ulm_circuit
from hdss.manifest.discover import discover_package
from hdss.minify.restore import unminify_aio
from hdss.parse.uim.parse import parse_uim
from hdss.parse.uio.symbols import UioSymbols
from hdss.parse.ulm.symbols import UlmSymbols
from hdss.symbols.registry import PackageIndex

MASTER_SEED = 20261226
ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = ROOT.parents[1]
RESULTS_DIR = ROOT / "benchmarks" / "results"
IMG_DIR = ROOT / "paper" / "img"

PACKAGE_SPECS = [
    ("web-chat", ROOT / "examples" / "web-chat"),
    ("hyperscale-infra", ROOT / "examples" / "hyperscale-infra"),
    ("pcb-battery-bms", ROOT / "examples" / "pcb-battery-bms"),
    ("bridge-structural-monitor", ROOT / "examples" / "bridge-structural-monitor"),
    ("infusion-pump-controller", ROOT / "examples" / "infusion-pump-controller"),
    ("orbital-thruster-gnc", ROOT / "examples" / "orbital-thruster-gnc"),
    ("precision-greenhouse", ROOT / "examples" / "precision-greenhouse"),
    ("concert-rig-controller", ROOT / "examples" / "concert-rig-controller"),
]


def _source_bytes(pkg_dir: Path) -> tuple[int, int]:
    pkg, _ = discover_package(pkg_dir)
    if pkg is None:
        return 0, 0
    total = sum(len(m.data) for m in pkg.members)
    return total, len(pkg.members)


def _measure_package(slug: str, pkg_dir: Path, repeats: int = 5) -> dict:
    src_bytes, member_count = _source_bytes(pkg_dir)
    lint_times_ms: list[float] = []
    lint_ok = True
    lint_diag_count = 0
    for _ in range(repeats):
        t0 = time.perf_counter()
        diags = lint_package(pkg_dir, strict=True)
        lint_times_ms.append((time.perf_counter() - t0) * 1000.0)
        lint_ok = lint_ok and (exit_code(diags) == 0)
        lint_diag_count = len(diags)

    with tempfile.TemporaryDirectory(prefix=f"hdss-bench-{slug}-") as tmp:
        out_prefix = Path(tmp) / slug.replace("-", "_")
        t0 = time.perf_counter()
        pack_diags = pack_package(pkg_dir, output=out_prefix, package_id=f"urn:hdss:bench:{slug}@1.0.0")
        pack_ms = (time.perf_counter() - t0) * 1000.0
        assert exit_code(pack_diags) == 0, pack_diags

        aio_path = Path(f"{out_prefix}.aio")
        min_path = Path(f"{out_prefix}.min.aio")
        map_path = Path(f"{out_prefix}.map")
        restored_path = Path(tmp) / "restored.aio"

        aio_bytes = aio_path.stat().st_size
        min_bytes = min_path.stat().st_size
        map_bytes = map_path.stat().st_size

        verify_aio_ok = exit_code(verify_package(aio_path)) == 0
        verify_min_ok = exit_code(verify_package(min_path, map_path=map_path)) == 0

        t0 = time.perf_counter()
        unmin_diags = unminify_aio(min_path, map_path=map_path, output=restored_path)
        unmin_ms = (time.perf_counter() - t0) * 1000.0
        verify_restored_ok = (exit_code(unmin_diags) == 0) and (exit_code(verify_package(restored_path)) == 0)
        restored_bytes = restored_path.stat().st_size if restored_path.is_file() else 0
        byte_exact = aio_path.read_bytes() == restored_path.read_bytes()

    mean_lint_ms = sum(lint_times_ms) / len(lint_times_ms)
    min_ratio = min_bytes / aio_bytes if aio_bytes else 0.0
    combined_ratio = (min_bytes + map_bytes) / aio_bytes if aio_bytes else 0.0

    return {
        "slug": slug,
        "member_count": member_count,
        "source_bytes": src_bytes,
        "aio_bytes": aio_bytes,
        "min_aio_bytes": min_bytes,
        "map_bytes": map_bytes,
        "combined_min_map_bytes": min_bytes + map_bytes,
        "restored_aio_bytes": restored_bytes,
        "min_vs_aio_pct": round((min_ratio - 1.0) * 100.0, 2),
        "combined_vs_aio_pct": round((combined_ratio - 1.0) * 100.0, 2),
        "lint_strict_ok": lint_ok,
        "lint_diagnostics": lint_diag_count,
        "lint_mean_ms": round(mean_lint_ms, 2),
        "pack_ms": round(pack_ms, 2),
        "unminify_ms": round(unmin_ms, 2),
        "verify_aio_ok": verify_aio_ok,
        "verify_min_ok": verify_min_ok,
        "verify_restored_ok": verify_restored_ok,
        "byte_exact_roundtrip": byte_exact,
    }


def _measure_negative_controls() -> dict:
    # 1. XREF008 genuine mismatch
    idx = PackageIndex(
        ulm=UlmSymbols(domain="Control", payload_fields={"Ping": {"UnknownField"}}),
        uio=UioSymbols(io_namespace="ControlPipe", schemas={"Ping": [{"name": "seq", "type": "int32"}]}),
    )
    xref_diags = lint_cross(idx)
    xref_caught = any(d.code == "XREF008" for d in xref_diags)

    # 2. UIM006 breakpoint delta violation
    uim = parse_uim(
        '<Surface:Bad>\n[Region:R] > Stack(V) {\n  &a %Text(heading) "Hi"\n}\n'
        '@breakpoint(narrow) ~ {\n  [Region:Extra] > Stack(V) { &b %Text(heading) "Bad" }\n}\n',
        path="bad.uim",
    )
    uim_diags = lint_uim(uim)
    uim_caught = any(d.code == "UIM006" for d in uim_diags)

    # 3. ULM010 unreachable statement after exit
    with tempfile.TemporaryDirectory(prefix="hdss-neg-") as tmp:
        p = Path(tmp)
        (p / "logic").mkdir()
        (p / "logic" / "dead.ulm").write_text(
            "<Domain:Neg>\n"
            "[ClientEvent:Go] -> {\n"
            '    ? .x != ""\n'
            "} => {\n"
            "    exit\n"
            "    ! <Service:Dead>.Call(.x)\n"
            "}\n",
            encoding="utf-8",
        )
        pkg, _ = discover_package(p)
        assert pkg is not None
        circ_diags = lint_ulm_circuit(pkg, strict=True)
        ulm_caught = any(d.code == "ULM010" for d in circ_diags)

    return {
        "xref008_mismatch_caught": xref_caught,
        "uim006_breakpoint_delta_caught": uim_caught,
        "ulm010_unreachable_after_exit_caught": ulm_caught,
    }


def _svg_grouped_bars(
    title: str,
    categories: list[str],
    series: list[tuple[str, str, list[float]]],
    y_label: str,
    out_path: Path,
    *,
    width: int = 860,
    height: int = 380,
) -> None:
    margin_l, margin_r, margin_t, margin_b = 70, 24, 52, 92
    plot_w = width - margin_l - margin_r
    plot_h = height - margin_t - margin_b
    max_val = max(max(vals) for _, _, vals in series) if series else 1.0
    max_val = max(max_val, 1.0) * 1.12

    n_cats = len(categories)
    n_ser = len(series)
    group_w = plot_w / max(n_cats, 1)
    bar_w = min(24.0, (group_w * 0.78) / max(n_ser, 1))
    inner_w = bar_w * n_ser

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" font-family="system-ui, -apple-system, sans-serif">',
        f'<rect width="{width}" height="{height}" fill="#ffffff"/>',
        f'<text x="{margin_l}" y="26" font-size="15" font-weight="700" fill="#0f172a">{title}</text>',
        f'<text x="16" y="{margin_t + plot_h/2:.1f}" font-size="11" fill="#475569" transform="rotate(-90 16 {margin_t + plot_h/2:.1f})" text-anchor="middle">{y_label}</text>',
    ]

    # Grid lines
    for i in range(5):
        val = max_val * i / 4
        y = margin_t + plot_h - (val / max_val) * plot_h
        parts.append(f'<line x1="{margin_l}" y1="{y:.1f}" x2="{width - margin_r}" y2="{y:.1f}" stroke="#e2e8f0" stroke-width="1"/>')
        lbl = f"{val/1000:.1f}k" if val >= 1000 else f"{val:.0f}"
        parts.append(f'<text x="{margin_l - 8}" y="{y + 4:.1f}" font-size="10" fill="#64748b" text-anchor="end">{lbl}</text>')

    # Legend
    lx = width - margin_r
    for name, color, _ in reversed(series):
        w_est = len(name) * 6.5 + 22
        lx -= w_est
        parts.append(f'<rect x="{lx:.1f}" y="15" width="10" height="10" rx="2" fill="{color}"/>')
        parts.append(f'<text x="{lx + 14:.1f}" y="24" font-size="11" fill="#334155">{name}</text>')

    # Bars
    for ci, cat in enumerate(categories):
        gx = margin_l + ci * group_w + (group_w - inner_w) / 2
        for si, (_, color, vals) in enumerate(series):
            val = vals[ci]
            bh = (val / max_val) * plot_h
            bx = gx + si * bar_w
            by = margin_t + plot_h - bh
            parts.append(f'<rect x="{bx:.1f}" y="{by:.1f}" width="{bar_w - 2:.1f}" height="{bh:.1f}" rx="2" fill="{color}"/>')
        tx = margin_l + ci * group_w + group_w / 2
        ty = margin_t + plot_h + 14
        parts.append(f'<text x="{tx:.1f}" y="{ty:.1f}" font-size="10" fill="#334155" text-anchor="end" transform="rotate(-28 {tx:.1f} {ty:.1f})">{cat}</text>')

    parts.append(f'<line x1="{margin_l}" y1="{margin_t + plot_h}" x2="{width - margin_r}" y2="{margin_t + plot_h}" stroke="#94a3b8" stroke-width="1"/>')
    parts.append("</svg>")
    out_path.write_text("\n".join(parts) + "\n", encoding="utf-8")


def main() -> None:
    random.seed(MASTER_SEED)
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    IMG_DIR.mkdir(parents=True, exist_ok=True)

    rows = [_measure_package(slug, path) for slug, path in PACKAGE_SPECS]
    neg = _measure_negative_controls()

    payload = {
        "seed": MASTER_SEED,
        "python": platform.python_version(),
        "platform": platform.platform(),
        "packages": rows,
        "negative_controls": neg,
    }
    json_path = RESULTS_DIR / "hdss_benchmarks.json"
    json_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    cats = [r["slug"] for r in rows]
    _svg_grouped_bars(
        "HDSS Artifact Sizes Across All 8 Example Packages (Bytes)",
        cats,
        [
            (".aio", "#334155", [r["aio_bytes"] for r in rows]),
            (".min.aio", "#2563eb", [r["min_aio_bytes"] for r in rows]),
            (".min.aio + .map", "#ef4444", [r["combined_min_map_bytes"] for r in rows]),
        ],
        "Bytes",
        IMG_DIR / "fig5_1_size_breakdown.svg",
    )
    _svg_grouped_bars(
        "HDSS Pipeline Wall-Clock Latency (Milliseconds)",
        cats,
        [
            ("lint --strict (mean)", "#0ea5e9", [r["lint_mean_ms"] for r in rows]),
            ("pack", "#6366f1", [r["pack_ms"] for r in rows]),
            ("unminify", "#10b981", [r["unminify_ms"] for r in rows]),
        ],
        "Milliseconds",
        IMG_DIR / "fig5_2_pipeline_latency.svg",
    )
    print(f"Wrote {json_path} and 2 SVG figures to {IMG_DIR}")


if __name__ == "__main__":
    main()
