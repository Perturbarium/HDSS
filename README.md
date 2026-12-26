# HDSS

**High-Density Semantic Scripting** (v0.5.0, Rev 90)

![Version](https://img.shields.io/badge/version-0.5.0-blue)
![Python](https://img.shields.io/badge/python-3.11%2B-blue)
![Code License](https://img.shields.io/badge/code-Apache--2.0-green)
![Docs License](https://img.shields.io/badge/docs-CC%20BY%204.0-lightgrey)

HDSS is a multi-subset specification model, digest-verified bundle format, and Python CLI for cross-domain system synthesis. Rather than overloading one monolithic language, it isolates three orthogonal markup subsets and validates their cross-references inside an environment-agnostic bundle (**AIO**):

| Subset | Acronym | Extension | Spec | Purpose |
| --- | --- | --- | --- | --- |
| Universal Logic Markup | **ULM** | `.ulm` | [ULM.md](ULM.md) | Domains, events, guards, service calls, payloads |
| Universal IO Markup | **UIO** | `.uio` | [UIO.md](UIO.md) | Channels (network, bus, serial, signal, PCB), frame schemas, overloads, routes |
| Universal Interface Markup | **UIM** | `.uim` | [UIM.md](UIM.md) | Surfaces, regions, layout primitives, slots, affordances, state guards |

Operators are **not shared** across subsets. Each grammar parses its own file extension independently; cross-file consistency is checked by the package linter (`XREF001` through `XREF008`) and ULM circuit analyzer (`ULM010` through `ULM015`).

Read the full overview in [HDSS.md](HDSS.md), the bundle specification in [AIO.md](AIO.md), the minified wire format in [BYTECODE.md](BYTECODE.md), and the publish-ready paper in [paper.pdf](paper.pdf) ([paper.html](paper.html), [paper.md](paper.md)).

---

## Quick Start

```bash
git clone https://github.com/Perturbarium/HDSS.git
cd HDSS/tooling

python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"

# Lint, pack, verify, and preview an example package
hdss lint ../examples/web-chat/ --strict
hdss pack ../examples/web-chat/ -o /tmp/web_chat --id urn:hdss:example:web-chat@0.5.0
hdss verify /tmp/web_chat.aio
hdss verify /tmp/web_chat.min.aio --map /tmp/web_chat.map
hdss preview ../examples/hyperscale-infra/ --open

# Run the test suite
pytest -q
```

---

## CLI Reference

| Command | Purpose |
| --- | --- |
| `hdss lint <dir> [--strict]` | Parse all subsets, merge multi-file symbols, validate `XREF001`–`008` and ULM circuits (`--strict` promotes proven `ULM010`–`014` to errors) |
| `hdss pack <dir> -o <prefix>` | Emit `PREFIX.aio`, dictionary-encoded `PREFIX.min.aio`, and paired `PREFIX.map` |
| `hdss verify <file.aio> [--map <file.map>]` | Recompute member SHA-256 digests, `root_digest`, and `.map` coupling (`AIO010`) |
| `hdss unminify <file.min.aio> --map <file.map>` | Restore semantic source records from `.min.aio` + `.map` |
| `hdss unpack <file.aio> -o <dir> [--map <file.map>]` | Extract bundle members to a directory |
| `hdss preview <dir> [--port 8765] [--out-dir <dir>]` | Serve or export the interactive HDSS Studio preview workbench |

See [tooling/README.md](tooling/README.md) for parser architecture and event conventions.

---

## Interactive Studio Preview

`hdss preview` launches a self-contained HTML workbench (zero external CDN dependencies) with:

- Searchable sidebar surface rail and responsive index card grid
- **X-Ray mode** highlighting `[Region:...]` boundaries, `bind:` paths, and `@on:` event bindings
- **Desktop / Narrow** viewport toggle (`@breakpoint(narrow)`) and **Light / Dark** canvas mode
- Multi-field guard state pickers derived directly from `.uim`
- **Live ULM guard validation** and an **execution trace console** derived directly from `logic/*.ulm` and `io/*.uio` (`PASS`, `BLOCKED`, `UNWIRED`, simulated `<Service:...>` calls, and emitted `[Payload:...] -> ::frame_id`)

---

## Examples

All 8 packages pass `hdss lint --strict`, `hdss pack`, and `hdss verify` (both `.aio` and `.min.aio --map`):

| Example | Domain | Channel / Transport | Highlights |
| --- | --- | --- | --- |
| [web-chat](examples/web-chat/) | Web client/server | `network` / `$JSON` (TLS) | 6 surfaces, login, friends, messaging, groups |
| [hyperscale-infra](examples/hyperscale-infra/) | Cloud control plane | 12 `network` / `$Proto` (mTLS) | 12 domains, 12 surfaces, 22 service bindings, [ARCHITECTURE.md](examples/hyperscale-infra/ARCHITECTURE.md) |
| [pcb-battery-bms](examples/pcb-battery-bms/) | PCB / electronics | `pcb` / `$CAN` (`crc16`) | Thermal cutoff contactor, cell balancing, PIN cutoff |
| [bridge-structural-monitor](examples/bridge-structural-monitor/) | Civil / mechanical eng | `bus` / `$Modbus` (`crc16`) | Strain evaluation, TMD damping, barrier interlock |
| [infusion-pump-controller](examples/infusion-pump-controller/) | Biomedical / clinical | `serial` / `$HL7` (mTLS) | Occlusion halt, nurse-call alarm, drug limits |
| [orbital-thruster-gnc](examples/orbital-thruster-gnc/) | Aerospace GNC | `signal` / `$CCSDS` (`aes256_gcm`) | Star tracker lock, delta-V burn, safe mode |
| [precision-greenhouse](examples/precision-greenhouse/) | Controlled-env ag | `bus` / `$CBOR` (`aes128`) | VPD/CO2 misting, EC fertigation, blackout shade |
| [concert-rig-controller](examples/concert-rig-controller/) | Live audio & DMX | `network` / `$OSC` (`vlan_isolated`) | DSP brickwall limiter, DMX cues, house lights |

Walkthroughs: [examples/web-chat.md](examples/web-chat.md) (wire client/server) and [examples/library-package.md](examples/library-package.md) (`[Event:...]`-only libraries).

---

## Package Layout

Emit-time overlays hold concrete targets and secrets and are excluded from `.aio`:

```text
project/
├── logic/*.ulm                    # packed into .aio
├── io/*.uio                       # packed into .aio
├── interface/*.uim                # packed into .aio
├── presentation.yaml              # packed into .aio
├── environment.schema.yaml        # agnostic slot declarations (packed)
├── target.overlay.yaml.example    # emit-time only (excluded from .aio)
└── environment.sealed.yaml.example # secrets (excluded from .aio)
```

---

## Repository Structure

```text
HDSS/
├── README.md            # overview and quick start
├── README.ai.md         # AI synthesis reference
├── HDSS.md              # paradigm, anchoring, compilation pipeline
├── AIO.md               # agnostic bundle format
├── BYTECODE.md          # dictionary-encoded wire format
├── ULM.md / UIO.md / UIM.md  # subset specifications
├── paper/               # sharded publish-ready paper SSOT (0.Abstract -> 12.References)
├── paper.md / .html / .pdf   # generated monolith, HTML (vendored KaTeX), and PDF
├── benchmarks/          # seeded validation script + JSON results
├── scripts/genpaper.sh  # paper build pipeline (Pandoc + KaTeX + headless Chrome)
├── tooling/             # Python CLI and pytest suite (73 tests)
├── examples/            # 8 validated cross-domain packages
├── vendor/katex/        # offline KaTeX bundle
├── LICENSE              # Apache-2.0 (code)
└── LICENSE-DOCS         # CC BY 4.0 (paper & specs)
```

---

## Paper & Benchmarks

Measured end-to-end by [benchmarks/run_validation.py](benchmarks/run_validation.py) (seed `20261226`, saved in [benchmarks/results/hdss_benchmarks.json](benchmarks/results/hdss_benchmarks.json)):

- **8/8** example packages pass `hdss lint --strict` with 0 diagnostics (`5.66–47.06 ms` mean) and `verify` on `.aio`, `.min.aio --map`, and `unminify`-restored `.aio`.
- **3/3** negative-control defect injections (`XREF008`, `UIM006`, `ULM010`) are detected.
- Standalone `.min.aio` compresses bundles by **-25.84% to -39.20%** vs `.aio` (best on 38-member `hyperscale-infra`: `53,428 B -> 32,485 B`).
- Bundling `.min.aio + .map` together is **+21.68% to +58.49% larger** than `.aio`, so `.map` must be held out-of-band for net wire savings at these sizes.

Rebuild the paper outputs:

```bash
./tooling/.venv/bin/python benchmarks/run_validation.py
./scripts/genpaper.sh
```

---

## Scope & Limitations

- **`hdss emit` is not yet implemented.** v0.5 covers lint, pack, minify, verify, unminify, unpack, and interactive preview.
- **`unminify` is semantically reversible, not byte-for-byte lossless.** Minification strips comments and whitespace before digest recomputation.
- **`.map` overhead applies when bundled with `.min.aio`.** See Section 5 and Theorem 6.3 in [paper.md](paper.md) for the cached-map break-even condition.

---

## License

- **Code, tooling, benchmarks, scripts, and examples:** [Apache-2.0](LICENSE)
- **Paper and specification prose:** [CC BY 4.0](LICENSE-DOCS)
