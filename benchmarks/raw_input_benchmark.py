#!/usr/bin/env python3
"""Raw natural-language input -> HDSS compression benchmark.

Compares complete natural-language specifications in benchmarks/raw_input/<slug>.md
against the corresponding HDSS example packages (source, .aio, .min.aio, gzip(NL) baseline).

Note: Because tiktoken is not a required dependency of hdss, token counts are
reported as a clearly labeled word/punctuation regex estimate (est_tokens).
"""
from __future__ import annotations

import gzip
import json
import re
import tempfile
from pathlib import Path

from hdss.aio.pack import pack_package
from hdss.diagnostics import exit_code
from hdss.manifest.discover import discover_package

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "benchmarks" / "raw_input"
RESULTS_DIR = ROOT / "benchmarks" / "results"
IMG_DIR = ROOT / "paper" / "img"

TOKEN_RE = re.compile(r"[A-Za-z0-9_]+|[^\sA-Za-z0-9_]")

SLUGS = [
    "web-chat",
    "hyperscale-infra",
    "pcb-battery-bms",
    "bridge-structural-monitor",
    "infusion-pump-controller",
    "orbital-thruster-gnc",
    "precision-greenhouse",
    "concert-rig-controller",
]


def _est_tokens(text: str) -> int:
    return len(TOKEN_RE.findall(text))


def _measure(slug: str) -> dict:
    nl_path = RAW_DIR / f"{slug}.md"
    if not nl_path.is_file():
        raise FileNotFoundError(f"Missing natural-language spec: {nl_path}")
    nl_text = nl_path.read_text(encoding="utf-8")
    nl_bytes = len(nl_text.encode("utf-8"))
    nl_gzip_bytes = len(gzip.compress(nl_text.encode("utf-8"), compresslevel=9))
    nl_words = len(nl_text.split())
    nl_est_tokens = _est_tokens(nl_text)

    pkg_dir = ROOT / "examples" / slug
    pkg, _ = discover_package(pkg_dir)
    if pkg is None:
        raise RuntimeError(f"Could not discover package: {pkg_dir}")
    hdss_source_text = "\n".join(m.data.decode("utf-8") for m in pkg.members)
    hdss_source_bytes = sum(len(m.data) for m in pkg.members)
    hdss_source_gzip_bytes = len(gzip.compress(hdss_source_text.encode("utf-8"), compresslevel=9))
    hdss_est_tokens = _est_tokens(hdss_source_text)

    with tempfile.TemporaryDirectory(prefix=f"hdss-raw-bench-{slug}-") as tmp:
        from hdss.minify.dict_codec import parse_bytecode_file, serialize_bc2

        out_prefix = Path(tmp) / slug.replace("-", "_")
        diags = pack_package(pkg_dir, output=out_prefix, package_id=f"urn:hdss:bench:{slug}@0.5.0")
        assert exit_code(diags) == 0, diags
        aio_bytes = Path(f"{out_prefix}.aio").stat().st_size
        min_aio_path = Path(f"{out_prefix}.min.aio")
        min_aio_bytes = min_aio_path.stat().st_size
        map_bytes = Path(f"{out_prefix}.map").stat().st_size
        dictionary, payloads = parse_bytecode_file(min_aio_path.read_text(encoding="utf-8"))
        bc2_bytes = len(serialize_bc2(dictionary, payloads).encode("utf-8"))

    return {
        "slug": slug,
        "nl_bytes": nl_bytes,
        "nl_words": nl_words,
        "nl_est_tokens": nl_est_tokens,
        "nl_gzip_bytes": nl_gzip_bytes,
        "hdss_source_bytes": hdss_source_bytes,
        "hdss_source_est_tokens": hdss_est_tokens,
        "hdss_source_gzip_bytes": hdss_source_gzip_bytes,
        "aio_bytes": aio_bytes,
        "min_aio_bytes": min_aio_bytes,
        "bc2_bytes": bc2_bytes,
        "map_bytes": map_bytes,
        "source_vs_nl_pct": round((hdss_source_bytes / nl_bytes - 1.0) * 100.0, 2),
        "aio_vs_nl_pct": round((aio_bytes / nl_bytes - 1.0) * 100.0, 2),
        "min_aio_vs_nl_pct": round((min_aio_bytes / nl_bytes - 1.0) * 100.0, 2),
        "bc2_vs_nl_pct": round((bc2_bytes / nl_bytes - 1.0) * 100.0, 2),
        "bc2_vs_min_pct": round((bc2_bytes / min_aio_bytes - 1.0) * 100.0, 2),
        "tokens_source_vs_nl_pct": round((hdss_est_tokens / nl_est_tokens - 1.0) * 100.0, 2),
    }


def _svg_comparison(rows: list[dict], out_path: Path, width: int = 880, height: int = 390) -> None:
    margin_l, margin_r, margin_t, margin_b = 70, 24, 54, 96
    plot_w = width - margin_l - margin_r
    plot_h = height - margin_t - margin_b
    series = [
        ("NL spec", "#64748b", [r["nl_bytes"] for r in rows]),
        ("HDSS source", "#0ea5e9", [r["hdss_source_bytes"] for r in rows]),
        (".min.aio", "#2563eb", [r["min_aio_bytes"] for r in rows]),
        ("gzip(NL)", "#f59e0b", [r["nl_gzip_bytes"] for r in rows]),
    ]
    max_val = max(max(vals) for _, _, vals in series) * 1.12
    n_cats = len(rows)
    n_ser = len(series)
    group_w = plot_w / n_cats
    bar_w = min(20.0, (group_w * 0.8) / n_ser)
    inner_w = bar_w * n_ser

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" font-family="system-ui, -apple-system, sans-serif">',
        f'<rect width="{width}" height="{height}" fill="#ffffff"/>',
        f'<text x="{margin_l}" y="26" font-size="15" font-weight="700" fill="#0f172a">Natural Language Spec vs HDSS Source, .min.aio, and gzip(NL)</text>',
        f'<text x="16" y="{margin_t + plot_h/2:.1f}" font-size="11" fill="#475569" transform="rotate(-90 16 {margin_t + plot_h/2:.1f})" text-anchor="middle">Bytes</text>',
    ]
    for i in range(5):
        val = max_val * i / 4
        y = margin_t + plot_h - (val / max_val) * plot_h
        parts.append(f'<line x1="{margin_l}" y1="{y:.1f}" x2="{width - margin_r}" y2="{y:.1f}" stroke="#e2e8f0"/>')
        lbl = f"{val/1000:.1f}k" if val >= 1000 else f"{val:.0f}"
        parts.append(f'<text x="{margin_l - 8}" y="{y + 4:.1f}" font-size="10" fill="#64748b" text-anchor="end">{lbl}</text>')

    lx = width - margin_r
    for name, color, _ in reversed(series):
        w_est = len(name) * 6.5 + 22
        lx -= w_est
        parts.append(f'<rect x="{lx:.1f}" y="15" width="10" height="10" rx="2" fill="{color}"/>')
        parts.append(f'<text x="{lx + 14:.1f}" y="24" font-size="11" fill="#334155">{name}</text>')

    for ci, row in enumerate(rows):
        gx = margin_l + ci * group_w + (group_w - inner_w) / 2
        for si, (_, color, vals) in enumerate(series):
            val = vals[ci]
            bh = (val / max_val) * plot_h
            bx = gx + si * bar_w
            by = margin_t + plot_h - bh
            parts.append(f'<rect x="{bx:.1f}" y="{by:.1f}" width="{bar_w - 2:.1f}" height="{bh:.1f}" rx="2" fill="{color}"/>')
        tx = margin_l + ci * group_w + group_w / 2
        ty = margin_t + plot_h + 14
        parts.append(f'<text x="{tx:.1f}" y="{ty:.1f}" font-size="10" fill="#334155" text-anchor="end" transform="rotate(-28 {tx:.1f} {ty:.1f})">{row["slug"]}</text>')

    parts.append(f'<line x1="{margin_l}" y1="{margin_t + plot_h}" x2="{width - margin_r}" y2="{margin_t + plot_h}" stroke="#94a3b8"/>')
    parts.append("</svg>")
    out_path.write_text("\n".join(parts) + "\n", encoding="utf-8")


def main() -> None:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    IMG_DIR.mkdir(parents=True, exist_ok=True)

    rows = [_measure(slug) for slug in SLUGS]
    payload = {
        "token_estimator": "regex word/punctuation estimate (not tiktoken)",
        "examples": rows,
    }
    out_json = RESULTS_DIR / "raw_input_benchmark.json"
    out_json.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    _svg_comparison(rows, IMG_DIR / "fig5_3_raw_input_compression.svg")

    print(f"{'example':<27} {'NL(B)':>7} {'src(B)':>7} {'min(B)':>7} {'bc2(B)':>7} {'gzNL(B)':>8} {'bc2/NL':>8} {'bc2/min':>8}")
    print("-" * 87)
    for r in rows:
        print(
            f"{r['slug']:<27} {r['nl_bytes']:>7} {r['hdss_source_bytes']:>7} "
            f"{r['min_aio_bytes']:>7} {r['bc2_bytes']:>7} {r['nl_gzip_bytes']:>8} "
            f"{r['bc2_vs_nl_pct']:>+7.1f}% {r['bc2_vs_min_pct']:>+7.1f}%"
        )
    print(f"\nWrote {out_json} and {IMG_DIR / 'fig5_3_raw_input_compression.svg'}")


if __name__ == "__main__":
    main()
