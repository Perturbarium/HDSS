![HDSS — High-Density Semantic Scripting](banner.jpg)

# HDSS

**High-Density Semantic Scripting**

![Version](https://img.shields.io/badge/version-0.6.0-blue)
![Python](https://img.shields.io/badge/python-3.11%2B-blue)
![Code License](https://img.shields.io/badge/code-Apache--2.0-green)
![Docs License](https://img.shields.io/badge/docs-CC%20BY%204.0-lightgrey)

HDSS is designed so **AI agents can quickly turn a rough idea into a locked, testable blueprint** before anyone writes production code.

A normal written plan is vague, easy to misread, and drifts the moment coding starts. Instead, an AI produces **three small, separate files** that can be automatically checked, packed, and clicked through in a browser:

| File | What goes in it | Spec |
| --- | --- | --- |
| `.ulm` | **Logic:** events, checks, service calls, and outputs | [ULM.md](ULM.md) |
| `.uio` | **IO:** how data moves (network, CAN bus, serial, radio, PCB) and message shapes | [UIO.md](UIO.md) |
| `.uim` | **Interface:** screens, layout, inputs, buttons, and status messages | [UIM.md](UIM.md) |

Each file type has its own small parser and its own symbols, so they never clash. Then the `hdss` command-line tool checks that all three agree with each other, packs them into one tamper-checked bundle (`.aio`), optionally shrinks that bundle for sending over the wire (`.min.aio` + `.map`), and opens an interactive browser preview you can click through.

Secrets and deployment details (API keys, server addresses, target languages) stay in separate files that are **never** packed into the bundle.

For the full details, see [HDSS.md](HDSS.md), [AIO.md](AIO.md), [BYTECODE.md](BYTECODE.md), or the paper in [paper/paper.pdf](paper/paper.pdf) ([paper/paper.html](paper/paper.html), [paper/paper.md](paper/paper.md)).

---

## The Three Languages at a Glance

Each language has its own file extension and its own symbols. Symbols do not share meanings across files.

### `.ulm` (Logic)
Describes what happens when an event fires.

| Symbol | Meaning | Example |
| --- | --- | --- |
| `<Domain:Name>` | Declares the logic domain | `<Domain:BatteryBms>` |
| `[ClientEvent:Name]` / `[ServerEvent:Name]` / `[Event:Name]` | Names a trigger | `[ClientEvent:StartCellBalance]` |
| `-> { ... }` | Preconditions (guards) checked before running | `? .pack_id != ""` (or shorthand `? .pack_id`) |
| `=> { ... }` | Actions to run when guards pass | `! <Service:MosfetDriver>.OpenMainContactor(.pack_id)` |
| `~ { ... }` | Fallback branch when an `if` check fails | `$ok == true { ... } ~ { ... }` |
| `[Payload:Name(...)]` | Builds an outgoing message | `[Payload:BalanceCmd(PackId: .pack_id)]` |
| `exit` | Stops running the current handler | `exit` |

Full guide: [ULM.md](ULM.md).

### `.uio` (IO and Protocols)
Describes how data moves and the exact shape of every message.

| Symbol | Meaning | Example |
| --- | --- | --- |
| `<IO:Name>` | Names the channel/protocol | `<IO:BmsBus>` |
| `@Channel(...)` / `@Transport(...)` | Channel kind, encoding, and security | `@Channel(type: pcb)` |
| `::frame_id $Schema { ... }` | Defines a message ID and its typed fields | `::balance_cmd $BalanceCmd { pack_id: string, target_mv: int32 }` |
| `< { ... }` | Adds extra fields to an existing message | `::paxos_write $Req { id: string } < { hash: string }` |
| `[Ingress:...] -> { ... }` | Routes incoming frames to logic events | `::cell_telemetry -> [ServerEvent:OnCellTelemetryReceived]` |
| `[Egress:...] -> { ... }` | Routes outgoing payloads to frames | `[Payload:BalanceCmd] -> ::balance_cmd` |

Full guide: [UIO.md](UIO.md).

### `.uim` (Interface)
Describes screens, layout, controls, and conditional alerts.

| Symbol | Meaning | Example |
| --- | --- | --- |
| `<Surface:Name>` | Names a screen | `<Surface:BmsBenchConsole>` |
| `[Region:Name] > Layout(...)` | Groups elements (`Stack`, `Cluster`, `Scroll`, etc.) | `[Region:Form] > Stack(V, stretch)` |
| `&slot` | Gives a control a unique name on the screen | `&pack_id` |
| `!Role(...)` | Interactive control (`Field`, `PrimaryAction`, `DestructiveAction`, `Link`) | `!PrimaryAction(on: [ClientEvent:StartCellBalance]) "Start"` |
| `%Preset(...)` | Display styling (`Text`, `Icon`, `Alert`, `Badge`, `Body`) | `%Alert(danger) "Thermal cutoff"` |
| `? cond => &slot ...` | Shows a control or alert only when a state matches | `? .bms_status == <BmsStatus:Nominal> => &ok %Alert(success) "OK"` |
| `@breakpoint(narrow) ~ { ... }` | Small-screen overrides | `@density(compact)` |

Full guide: [UIM.md](UIM.md).

---

## Try It

Requires Python 3.11+.

```bash
git clone https://github.com/Perturbarium/HDSS.git
cd HDSS/tooling

python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"

# Check an example package for errors
hdss lint ../examples/web-chat/ --strict

# Pack it into .aio, .min.aio, and .map files
hdss pack ../examples/web-chat/ -o /tmp/web_chat --id urn:hdss:example:web-chat@0.6.0

# Confirm the bundles were not changed or corrupted
hdss verify /tmp/web_chat.aio
hdss verify /tmp/web_chat.min.aio --map /tmp/web_chat.map

# Open an interactive preview in your browser
hdss preview ../examples/hyperscale-infra/ --open

# Run the tests (73 tests)
pytest -q
```

---

## Commands

| Command | What it does |
| --- | --- |
| `hdss lint <dir> [--strict]` | Checks each file and verifies that logic, IO, and UI all line up (`--strict` turns dead/unreachable logic warnings into errors) |
| `hdss pack <dir> -o <prefix>` | Builds `PREFIX.aio`, a smaller `PREFIX.min.aio`, and the `PREFIX.map` needed to read it back |
| `hdss verify <file.aio> [--map <file.map>]` | Checks SHA-256 checksums on every file inside the bundle (and checks `.map` matches) |
| `hdss unminify <file.min.aio> --map <file.map>` | Turns a `.min.aio` back into readable markup using its `.map` |
| `hdss unpack <file.aio> -o <dir> [--map <file.map>]` | Extracts all files from a bundle into a folder |
| `hdss preview <dir> [--port 8765] [--out-dir <dir>]` | Launches (or saves) a clickable HTML preview of the UI |

See [tooling/README.md](tooling/README.md) for more on how the CLI works.

---

## What the Preview Does

`hdss preview` builds a self-contained HTML workbench (no external downloads needed) where you can:

- Browse and search all screens in a sidebar
- Click **X-Ray** to see region boxes, bound fields, and button events right on the screen
- Toggle **Narrow / Desktop** width and **Light / Dark** background
- Switch status states from dropdowns to see conditional alerts appear and disappear
- Test buttons against the real rules from `.ulm` files: empty required fields are highlighted in red, and valid clicks print a trace showing the inputs, service calls, and outgoing message

---

## Examples Included

All 8 examples pass `hdss lint --strict`, `hdss pack`, and `hdss verify`:

| Example | What it models | How it talks |
| --- | --- | --- |
| [web-chat](examples/web-chat/) | Chat app (login, friends, DMs, groups, 6 screens) | WebSocket / JSON (TLS) |
| [hyperscale-infra](examples/hyperscale-infra/) | Large cloud control plane (12 subsystems, 12 screens, [ARCHITECTURE.md](examples/hyperscale-infra/ARCHITECTURE.md)) | Protobuf (mTLS) |
| [pcb-battery-bms](examples/pcb-battery-bms/) | Battery management PCB (over-temp shutoff, cell balancing) | CAN bus (`crc16`) |
| [bridge-structural-monitor](examples/bridge-structural-monitor/) | Bridge stress sensors, wind dampers, lane barriers | Modbus (`crc16`) |
| [infusion-pump-controller](examples/infusion-pump-controller/) | Hospital infusion pump (blockage stop, nurse alarm, dose checks) | HL7 serial (mTLS) |
| [orbital-thruster-gnc](examples/orbital-thruster-gnc/) | Spacecraft pointing, thruster burns, safe mode | CCSDS radio (`aes256_gcm`) |
| [precision-greenhouse](examples/precision-greenhouse/) | Greenhouse misting, nutrient dosing, shade curtains | CBOR fieldbus (`aes128`) |
| [concert-rig-controller](examples/concert-rig-controller/) | Concert audio limiter, DMX stage lighting cues, house lights | OSC / sACN (isolated VLAN) |

More guides: [examples/web-chat.md](examples/web-chat.md) (client/server apps) and [examples/library-package.md](examples/library-package.md) (non-network libraries).

---

## Folder Layout of an HDSS Project

```text
my-project/
├── logic/*.ulm                      # rules and events (packed)
├── io/*.uio                         # channels and messages (packed)
├── interface/*.uim                  # screens and controls (packed)
├── presentation.yaml                # colors, spacing, sizes (packed)
├── environment.schema.yaml          # list of external services needed (packed)
├── target.overlay.yaml.example      # where to deploy (never packed)
└── environment.sealed.yaml.example  # secrets (never packed)
```

---

## What Is in This Repo

```text
HDSS/
├── README.md                 # this guide
├── README.ai.md              # quick reference for AI coding agents
├── HDSS.md                   # overall design
├── AIO.md                    # bundle format
├── BYTECODE.md               # compact format
├── ULM.md / UIO.md / UIM.md  # language guides
├── paper/
│   ├── sections/             # paper source sections
│   ├── img/                  # generated figures
│   ├── custom.css            # stylesheet
│   └── paper.md/.html/.pdf   # built paper outputs
├── benchmarks/               # benchmark script and saved JSON results
├── scripts/genpaper.sh       # rebuilds the paper
├── tooling/                  # Python CLI and tests (73 tests)
├── examples/                 # 8 working examples
├── vendor/katex/             # offline math rendering for the HTML paper
├── LICENSE                   # Apache-2.0 (code)
└── LICENSE-DOCS              # CC BY 4.0 (paper & docs)
```

---

## Benchmark Summary

From [benchmarks/run_validation.py](benchmarks/run_validation.py) (seed `20261226`, raw numbers in [benchmarks/results/hdss_benchmarks.json](benchmarks/results/hdss_benchmarks.json)):

- All **8/8** examples pass `hdss lint --strict` with zero errors (about `6–47 ms` each) and pass checksum checks before and after shrinking.
- All **3/3** deliberate broken-file checks (`XREF008`, `UIM006`, `ULM010`) are caught.
- By itself, `.min.aio` is **25.8% to 39.2% smaller** than `.aio`.
- If you send `.min.aio` and `.map` **together**, the pair is **21.7% to 58.5% bigger** than `.aio`. Shrinking only saves space when the receiver already has the `.map` file.

To rebuild the paper yourself:

```bash
./tooling/.venv/bin/python benchmarks/run_validation.py
./scripts/genpaper.sh
```

---

## Current Limits

- **Contract-only emitter planned (not yet built):** `hdss emit` is roadmapped to generate exact wire/protocol schemas (`.uio` -> `.proto`, C headers, TS/Python/Go structs, opcode tables), typed handler stubs (`.ulm`, no body codegen), and optional route/slot manifests (`.uim`). AI agents write the real idiomatic implementation inside those compiler-checked boundaries. Today HDSS checks, packs, shrinks, verifies, and previews specs.
- **Unminifying changes formatting:** comments and extra spacing are removed when shrinking, so `unminify` gives you back clean, valid markup with new checksums rather than the exact original bytes.
- **Map file size:** see above. Keep `.map` out-of-band if you want smaller transfers.

---

## Changelog

### v0.6.0 (2026-12-27)
- Added compact `BC2` codec (`HDSS/BC2:` built-in grammar dictionary, LEB128 varints, `zlib` level 9, `base64url`) cutting `.min.aio` by **-50.0% to -61.5%** across all 8 examples.
- Added `surface_defaults` inheritance in `presentation.yaml` and bare `? .field` truthy guard shorthand in preview contracts.
- Added plain-English `benchmarks/raw_input/*.md` specs and `benchmarks/raw_input_benchmark.py` (`BC2` is **-40.0% to -59.0%** smaller than full plain-English specs on all 8/8 examples).
- Added **The Three Languages at a Glance** overview to `README.md` and `AGENTS.md` at repository root.
- Clarified HDSS's role as **pre-code code**: AI agents write HDSS to plan and lock down the system before writing real code, while keeping it easy for humans to read and review (and prefilling glue/contract code for deterministic implementation). Roadmapped `hdss emit` as **contract-only** (`.uio` schemas, `.ulm` typed stubs without body codegen, optional `.uim` manifests).

### v0.5.0 (2026-12-26)
- First public standalone release (`Perturbarium/HDSS`), dual-licensed (`Apache-2.0` code, `CC BY 4.0` docs).
- Complete v0.5 CLI (`lint --strict`, `pack`, `verify`, `unminify`, `unpack`, `preview`), HDSS Studio workbench (X-Ray, live guard validation, execution trace), 8 validated cross-domain examples, seeded benchmark suite, and Rev 90 paper (`paper.md`, `paper.html`, `paper.pdf`).

---

## License

- **Code, CLI, benchmarks, scripts, and examples:** [Apache-2.0](LICENSE)
- **Paper and documentation:** [CC BY 4.0](LICENSE-DOCS)
