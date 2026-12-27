# AGENTS.md

Guide for coding and research agents working in **HDSS** (`Perturbarium/HDSS`).

## 1. Purpose & Workflow

HDSS is **pre-code code**: AI agents write HDSS (minified or otherwise) to plan and lock down a system before writing real code, while keeping it easy for humans to read and review, and prefilling glue/contract code for deterministic implementation:

1. Turn the user's idea into isolated `logic/*.ulm`, `io/*.uio`, `interface/*.uim`, `presentation.yaml`, and `environment.schema.yaml` files.
2. Run `hdss lint <pkg> --strict` and fix every diagnostic until it exits `0`.
3. Launch `hdss preview <pkg>` so the user can inspect screens, guard states, X-Ray bindings, and simulated action traces.
4. Once approved, lock the contract with `hdss pack <pkg> -o <prefix>` (keeping concrete targets and secrets in emit-time overlays).

## 2. Repository Map

| Path | Purpose |
| --- | --- |
| `README.md` | Plain-English overview, CLI quick start, and language summary |
| `docs/README.ai.md` | Synthesis reference for AI agents authoring HDSS packages |
| `docs/HDSS.md`, `docs/AIO.md`, `docs/BYTECODE.md` | Core paradigm, bundle format, and minified wire specifications |
| `docs/ULM.md`, `docs/UIO.md`, `docs/UIM.md` | Subset specifications (do not mix operator lexicons across subsets) |
| `tooling/hdss/` | Python CLI (`lint`, `pack`, `verify`, `unminify`, `unpack`, `preview`) |
| `tooling/tests/` | `pytest` suite (run from `tooling/`) |
| `tooling/templates/` | Self-contained HTML/CSS/JS templates for `hdss preview` |
| `examples/` | 8 validated packages (`web-chat`, `hyperscale-infra`, and 6 domain examples) |
| `benchmarks/` | `run_validation.py`, `raw_input_benchmark.py`, `raw_input/*.md`, `results/*.json` |
| `paper/sections/` | Sharded paper SSOT (`header.md`, `0.Abstract.md`, `0.5.TOC.md`, `1..13`, `footer.md`) |
| `paper/` | Generated paper outputs (`paper.md`, `paper.html`, `paper.pdf`), `custom.css`, `img/` |
| `scripts/genpaper.sh` | Compiles `paper/sections/` into `paper/paper.{md,html,pdf}` (vendored KaTeX) |
| `vendor/katex/` | Offline KaTeX assets used by `scripts/genpaper.sh` |

## 3. Common Commands

```bash
# Tests
cd tooling && .venv/bin/pytest -q

# Package checks
tooling/.venv/bin/hdss lint examples/web-chat/ --strict
tooling/.venv/bin/hdss pack examples/web-chat/ -o /tmp/web_chat --id urn:hdss:example:web-chat@0.6.0
tooling/.venv/bin/hdss verify /tmp/web_chat.aio
tooling/.venv/bin/hdss verify /tmp/web_chat.min.aio --map /tmp/web_chat.map
tooling/.venv/bin/hdss preview examples/hyperscale-infra/ --port 8765

# Benchmarks & paper rebuild
tooling/.venv/bin/python benchmarks/run_validation.py
tooling/.venv/bin/python benchmarks/raw_input_benchmark.py
./scripts/genpaper.sh
```

## 4. Non-Negotiable Rules

1. **Keep the three subsets isolated.** `.ulm`, `.uio`, and `.uim` use separate parsers and operator tables (`tooling/hdss/parse/{ulm,uio,uim}/`). Only UIO uses Lark at runtime.
2. **Merge all files per subset.** Cross-markup linting (`tooling/hdss/lint/runner.py`) must merge all `logic/*.ulm`, `io/*.uio`, and `interface/*.uim` files via `tooling/hdss/symbols/merge.py`.
3. **Never pack secrets or emit overlays.** Keep `target.overlay.yaml*` and `environment.sealed.yaml*` excluded from `.aio` bundles.
4. **Edit `paper/sections/*.md`, never generated outputs.** Always regenerate `paper/paper.md`, `paper/paper.html`, and `paper/paper.pdf` via `./scripts/genpaper.sh`.
5. **Paper formatting constraints:**
   - Keep `0.Abstract.md` -> `0.5.TOC.md` -> `1.Introduction.md` ordering.
   - No emdashes and no self-narration or commit history remarks in prose.
   - Avoid `\_` inside LaTeX `\text{...}` (breaks GitHub MathJax).
   - Always put a blank line before ordered lists (e.g., after `**Proof:**`).
6. **Never fabricate metrics.** Every reported number must come from `benchmarks/run_validation.py`, `benchmarks/raw_input_benchmark.py`, or a live `pytest` run. Keep `hdss emit` labeled as planned (contract-only: `.uio` schemas, `.ulm` typed stubs, optional `.uim` manifests; AI writes bodies) and not yet implemented.
7. **Keep raw-input benchmarks jargon-free.** Specs under `benchmarks/raw_input/*.md` must describe requirements in plain English with zero HDSS syntax or terminology.
8. **Licensing:** Code, tooling, benchmarks, scripts, and examples are `Apache-2.0` (`LICENSE`); paper and specification prose are `CC BY 4.0` (`LICENSE-DOCS`).
9. **Verify before committing.** Run `.venv/bin/pytest -q` in `tooling/`, and run `./scripts/genpaper.sh` whenever `paper/` or `benchmarks/results/` changes.
