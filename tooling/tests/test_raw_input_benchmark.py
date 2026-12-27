from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BENCH_DIR = ROOT / "benchmarks"
RAW_DIR = BENCH_DIR / "raw_input"


def test_every_example_has_raw_input_spec():
    examples = [
        p.name
        for p in (ROOT / "examples").iterdir()
        if p.is_dir() and (p / "presentation.yaml").is_file()
    ]
    assert len(examples) == 8
    for slug in examples:
        spec = RAW_DIR / f"{slug}.md"
        assert spec.is_file(), f"Missing raw input spec: {spec}"
        assert spec.stat().st_size > 1000


def test_raw_input_benchmark_runs_cleanly():
    sys.path.insert(0, str(BENCH_DIR))
    import raw_input_benchmark

    raw_input_benchmark.main()
    out_json = BENCH_DIR / "results" / "raw_input_benchmark.json"
    assert out_json.is_file()
    data = json.loads(out_json.read_text(encoding="utf-8"))
    assert len(data["examples"]) == 8
    for row in data["examples"]:
        assert row["nl_bytes"] > 0
        assert row["hdss_source_bytes"] > 0
        assert row["min_aio_bytes"] > 0
