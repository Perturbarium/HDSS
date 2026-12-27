**Authors:** Perturbarium Engineering  
**Date:** December 26, 2026  
**Revision:** Rev 91  
**License:** CC BY 4.0 (text), Apache-2.0 (code)  
**Revision Comment:** HDSS v0.6.0 release: BC2 compact codec, plain-English raw-input benchmarks (Section 5.6), contract-only emit roadmap, and Changelog (Section 13).


## Abstract

High-Density Semantic Scripting (HDSS) is a multi-subset specification and deterministic packaging model built with AI agents as its primary producers. It lets an agent rapidly turn a rough idea into a checkable, interactive blueprint that locks in a user's conceptual target before implementation begins, going beyond a static prose plan. Rather than overloading a single monolithic markup language, HDSS isolates three orthogonal domains: logic and state transitions (Universal Logic Markup, **ULM**, `.ulm`), wire/bus/PCB transport contracts (Universal IO Markup, **UIO**, `.uio`), and operator/user interface topology (Universal Interface Markup, **UIM**, `.uim`). It composes them via cross-markup anchor validation inside a digest-verified bundle format (Agnostic Intent Object, **AIO**, `.aio`). A dictionary-encoded minified container (`.min.aio`) paired with an external symbol map (`.map`) supports compact wire transfer without embedding deployment secrets.

This paper formalizes the HDSS v0.6 paradigm, cross-subset isolation rules, anchor-resolution semantics, bytecode dictionary encoding, and reference Python CLI (`megaliths/hdss/tooling/`). We evaluate the live implementation end-to-end across **8 domain packages** spanning web chat, a 12-plane hyperscale infrastructure control plane, PCB battery management, bridge structural monitoring, clinical infusion pumping, aerospace GNC, controlled-environment agriculture, and live audio/DMX stage rigging.

Measured by `benchmarks/run_validation.py` (seed `20261226`, Python 3.12.3, Linux x86_64): all **8/8** example packages pass `hdss lint --strict` with zero diagnostics; **8/8** pass `verify` on `.aio`, `.min.aio --map`, and `unminify`-restored `.aio`; and all **3/3** negative-control defect injections (`XREF008`, `UIM006`, `ULM010`) are detected. Standing alone, `.min.aio` reduces bundle size by **-25.84% to -39.20%** relative to `.aio` (best compression on the 38-member `hyperscale-infra` package: `53,428 B → 32,485 B`). As an explicit negative control, shipping `.min.aio + .map` **together** increases size by **+21.68% to +58.49%** over `.aio` across all tested packages, proving that the `.map` must be held out-of-band for net wire savings at these scales. In addition, `unminify` is semantically reversible rather than byte-for-byte identical (**0/8** byte-exact due to comment/whitespace stripping), and `hdss emit` is **not yet implemented** in v0.6 (roadmapped as contract-only: `.uio` schemas, `.ulm` typed stubs without body codegen, and optional `.uim` manifests, leaving implementation bodies to AI agents).

This document specifies the architecture, measured properties, honest limitations, and reference implementation of HDSS v0.6 for static specification, validation, packaging, and interactive workbench preview.


## Table of Contents

- [1. Introduction](#introduction) ([1.1 Terminology](#terminology))
- [2. Theoretical Foundation](#theoretical-foundation)
- [3. Methodology](#methodology)
- [4. Applications](#applications)
- [5. Empirical Validation](#empirical-validation)
- [6. Mathematical Proofs](#mathematical-proofs)
- [7. Discussion](#discussion)
- [8. Conclusion](#conclusion)
- [9. Moving Forward](#moving-forward)
- [10. Appendix A: Speculative Extensions](#appendix-a-speculative-extensions)
- [11. Algorithm Implementation Reference](#algorithm-implementation-reference)
- [12. References](#references)
- [13. Changelog](#changelog)


## 1. Introduction

Software and cyber-physical systems routinely fragment their behavioral truth across incompatible artifacts: business logic in application code, wire schemas in Protobuf/CAN/Modbus tables, UI layouts in component trees, and deployment bindings in ad hoc YAML. When humans or AI models synthesize changes against only one slice, drift emerges immediately: payload fields diverge from handlers, UI actions reference undeclared events, and secrets leak into shared specification bundles.

HDSS addresses this drift through **strict subset isolation paired with deterministic cross-markup anchoring**. Three compact, single-purpose languages carry non-overlapping operator lexicons: `.ulm` specifies events, guards, service invocations, and payloads; `.uio` specifies channel metadata, frame IDs, schemas (including cumulative overload extensions), and ingress/egress routes; and `.uim` specifies surface topology, layout primitives, affordances, and state guards. Cross-file integrity is checked by a package-level linker/linter rather than by merging the three grammars into one ambiguous language.

### 1.1 Terminology

- **HDSS (High-Density Semantic Scripting):** The overarching manifest package model composing ULM, UIO, UIM, `presentation.yaml`, and `environment.schema.yaml`. It is **not** a single monolithic programming language.
- **ULM (Universal Logic Markup, `.ulm`):** Subset encoding `<Domain:Name>`, event handlers (`[Event:...]`, `[ClientEvent:...]`, `[ServerEvent:...]`), preconditions (`?`), service/IO actions (`!`), and `[Payload:Name(...)]` constructors.
- **UIO (Universal IO Markup, `.uio`):** Subset parsed with Lark PEG specifying `<IO:Name>`, `@Channel(...)` / `@Transport(...)` directives, frame schemas (`::frame_id $Schema { ... }`), cumulative overload ladders (`< { ... }`), and `[Ingress:...]` / `[Egress:...]` route blocks.
- **UIM (Universal Interface Markup, `.uim`):** Subset parsed by a hand-rolled block parser specifying `<Surface:Name>`, nested `[Region:Name] > Primitive(...)` trees, `&slot` bindings, `!Role(...)` affordances, `%Preset(...)` presentation tags, and `@breakpoint(...) ~ { ... }` delta patches.
- **AIO (Agnostic Intent Object, `.aio`):** Text-framed multi-record bundle (`<<<HDSS/RECORD>>>` / `<<<HDSS/BODY>>>`) carrying `@manifest`, member digests, `root_digest`, and cross-markup anchors with zero emit-time secrets.
- **Minified Wire (`.min.aio`) & Map (`.map`):** A bytecode dictionary-encoded, identifier-obfuscated container paired with an external symbol restoration table.
- **Emit-Time Overlay:** `target.overlay.yaml` and `environment.sealed.yaml`, which are intentionally **excluded** from `.aio` bundles.
- **Library Package:** An HDSS package using only `[Event:Name]` (no wire `[ClientEvent:...]` or `[ServerEvent:...]` events), documented in `examples/library-package.md`.


## 2. Theoretical Foundation

### 2.1 Core Principles

HDSS is built on two design commitments:

1. **Grammatical Isolation:** Operators carry meaning strictly within their own subset extension. The same punctuation token may legally mean different things in `.ulm`, `.uio`, and `.uim` without polluting a shared parser table. This prevents grammar conflicts and lets each subset adopt the simplest reliable parser (Lark PEG for UIO, hand-rolled block parser for UIM, regex extraction plus expression AST for ULM).
2. **Agnostic Packaging:** Everything required to verify structural consistency lives inside the `.aio` bundle (`logic/*.ulm`, `io/*.uio`, `interface/*.uim`, `presentation.yaml`, `environment.schema.yaml`). Concrete cloud regions, credentials, and target language choices live strictly outside the bundle in emit-time overlays.

### 2.2 Formal Package Model

Let a package $P$ be the tuple

$$P = (L, I, U, T, E)$$

where $L = \{\ell_1, \dots, \ell_a\}$ is a finite set of `.ulm` logic modules, $I = \{i_1, \dots, i_b\}$ is a finite set of `.uio` IO modules, $U = \{u_1, \dots, u_c\}$ is a finite set of `.uim` interface surfaces, $T$ is `presentation.yaml` (optional), and $E$ is `environment.schema.yaml` (optional).

The symbol-merging step computes the package index $\mathcal{I}(P) = (\Sigma_L, \Sigma_I, \Sigma_U, D, S)$, where $\Sigma_L, \Sigma_I, \Sigma_U$ are the merged symbol tables across **all** files in $L, I, U$, $D$ is the set of declared domains, and $S$ is the set of `<Service:...>` bindings declared in $E$.

Core invariants enforced by `hdss lint`:

1. **Subset Disjointness (Invariant 1):** Forbidden cross-subset operators (e.g., `::` or `&` in `.ulm`) trigger `ULM000`/`ULM003`.
2. **Referential Closure (Invariant 2):** Every UIO ingress event targets a declared ULM event (`XREF001`); every UIO egress payload matches a ULM `[Payload:...]` (`XREF002`); every ULM payload has a UIO `$` schema (`XREF003`); every UIM `on:` binding targets a declared ULM event (`XREF004`); every UIM `bind:` domain exists in $D$ (`XREF005`).
3. **Case-Normalized Payload Parity (Invariant 3):** For every ULM payload field $f_L$ and UIO schema field set $F_I$, normalized comparison strips underscores and lowercases ($\nu(x) = \text{strip}(\text{lower}(x))$ where `_` is removed), ensuring `PascalCase` constructors satisfy `snake_case` wire schemas while rejecting genuinely absent fields (`XREF008`).
4. **Circuit Soundness (Invariant 4):** Under `--strict`, proven ULM control-flow defects (`ULM010`–`ULM014`: unreachable code after `exit`, contradictory branch, always-false entry guard, redundant guard, dead fallback) are promoted from warnings to errors.
5. **Digest Integrity (Invariant 5):** For every packed container with member digests $d_1, \dots, d_m$, verification recomputes each member SHA-256 digest and the aggregate `root_digest`, plus `aio_digest` coupling against any paired `.map`.

### 2.3 Key Definitions

- **Normalized field key:** $\nu(x) = \text{lower}(x)$ with `_` removed.
- **Standalone compression ratio:** $R_{\min}(P) = |\text{min.aio}| / |\text{aio}|$.
- **Bundled ratio (with map):** $R_{\text{both}}(P) = (|\text{min.aio}| + |\text{map}|) / |\text{aio}|$.
- **Semantic reversibility:** `unminify(min.aio, map)` yields a container $A'$ whose records parse cleanly and pass `verify(A')`, even when $A' \neq A$ byte-for-byte.


## 3. Methodology

The HDSS toolchain implements a six-stage pipeline over a package directory $P$:

1. **Discover** (`manifest/discover.py`): Collects `logic/*.ulm`, `io/*.uio`, `interface/*.uim`, `presentation.yaml`, and `environment.schema.yaml`, excluding emit-time overlays (`target.overlay.yaml*`, `environment.sealed.yaml*`).
2. **Parse & Subset Lint** (`parse/{ulm,uio,uim}/`, `lint/{ulm,uio,uim,ulm_circuit}.py`): Parses each subset independently, checks subset-local invariants, and runs ULM circuit analysis.
3. **Merge & Cross-Reference Lint** (`symbols/merge.py`, `lint/cross.py`): Merges symbols across **all** `.ulm`, `.uio`, and `.uim` files and evaluates `XREF001`–`XREF008`.
4. **Pack & Minify** (`aio/pack.py`, `minify/minify.py`, `minify/dict_codec.py`): Emits `BASENAME.aio` (source records + `@manifest` + anchors + SHA-256 digests), then obfuscates identifiers, strips formatting, encodes records against a shared JSON token dictionary into `BASENAME.min.aio`, and writes the paired `BASENAME.map`.
5. **Verify & Unminify** (`aio/verify.py`, `minify/restore.py`, `bundle/unpack.py`): Recomputes member digests, `root_digest`, and `.map` coupling (`AIO010`), and restores semantic source records from `.min.aio + .map`.
6. **Interactive Workbench Preview** (`preview/contracts.py`, `preview/render.py`, `preview/server.py`, `templates/*.j2`): Renders all `.uim` surfaces with `presentation.yaml` tokens, a searchable sidebar rail, X-Ray topology overlays (`[Region:...]`, `data-bind`, `data-event`), Narrow/Desktop breakpoint toggling, dark canvas mode, multi-field guard pickers, **live ULM guard input validation**, and an **execution trace console** displaying simulated `<Service:...>` calls and UIO `::frame_id` emissions.

### 3.1 Worked Cross-Markup Example (`pcb-battery-bms`)

In `examples/pcb-battery-bms/`, a thermal safety loop spans all three subsets:

- **UIO** (`io/bms_bus.uio`): declares `@Channel(type: pcb)`, `@Transport(encoding: $CAN, security: crc16)`, frame `::cell_telemetry $CellTelemetry`, and egress route `[Payload:BmsFaultFrame] -> ::bms_fault`.
- **ULM** (`logic/battery_bms.ulm`): handles `[ServerEvent:OnCellTelemetryReceived]`, checks `<Service:ThermalGuard>.CheckLimits(...)`, opens `<Service:MosfetDriver>.OpenMainContactor(.pack_id)` on overtemp, and emits `[Payload:BmsFaultFrame(PackId: .pack_id, Status: <BmsStatus:ThermalCutoff>, TempC: .max_temp_c)]`.
- **UIM** (`interface/bms_bench.uim`): binds `&pack_id` and masked `&operator_code`, wires `!DestructiveAction(on: [ClientEvent:RequestManualCutoff])`, and guards status alerts on `.bms_status`.

Notice that ULM passes `PackId` (`PascalCase`) while UIO defines `pack_id` (`snake_case`); Invariant 3 ($\nu$) reconciles both to `packid` without rejecting valid specs.

### 3.2 Computational Complexity Analysis

Let $N$ be total source bytes across $m$ member files and $K$ total distinct tokens in the dictionary.

- **Discovery & parsing:** $O(N)$ linear in input bytes (Lark PEG over `.uio`, single-pass block scan over `.uim`, regex/AST pass over `.ulm`).
- **Symbol merge & cross-ref lint:** $O(|S_L| + |S_I| + |S_U|)$ hash-set lookups; payload parity is $O(|P| \cdot |F_I|)$ per shared payload name.
- **Pack & digest:** $O(N)$ SHA-256 hashing over member bodies.
- **Dictionary minify:** $O(N + K \log K)$ tokenization and frequency-ordered dictionary construction.
- **Preview contract extraction:** $O(|L| + |I|)$ single pass over `.ulm` handler blocks and `.uio` egress junctions.


## 4. Applications

HDSS is designed for systems where multiple specialized concerns must stay mutually consistent under rapid human or AI-assisted iteration. Eight complete packages live under `megaliths/hdss/examples/` and are measured directly in Section 5:

- **4.1 Cloud & Hyperscale Control Planes (`hyperscale-infra`):** 12 logic domains, 12 wire planes (including cumulative overload `< { ... }` on Paxos writes), 12 SRE console surfaces, and 22 agnostic `<Service:...>` bindings covering Anycast GSLB, WAF/DDoS, B4 SDN, Envoy xDS mesh, Borg scheduling, Paxos/TrueTime storage, CDN/PubSub, zero-trust IAM, KMS/HSM, CI/CD canary, SLO burn-rate observability, and incident command.
- **4.2 Wire Client/Server Applications (`web-chat`):** Canonical conformance fixture with 6 UIM surfaces, login/friend/messaging/group workflows, and packed `.aio`/`.min.aio`/`.map` artifacts.
- **4.3 PCB & Embedded Electronics (`pcb-battery-bms`):** `@Channel(type: pcb)` over `$CAN` (`crc16`), modeling thermal cutoff contactors, passive cell balancing, and PIN-gated manual cutoff.
- **4.4 Civil & Mechanical Engineering (`bridge-structural-monitor`):** `@Channel(type: bus)` over `$Modbus` (`crc16`), modeling modal strain evaluation, tuned-mass damper actuation, and traffic barrier interlocks.
- **4.5 Biomedical & Clinical Devices (`infusion-pump-controller`):** `@Channel(type: serial)` over `$HL7` (`mTLS`), modeling line occlusion detection, nurse-call escalation, drug-library limits, and masked clinician PIN confirmation.
- **4.6 Aerospace GNC (`orbital-thruster-gnc`):** `@Channel(type: signal)` over `$CCSDS` (`aes256_gcm`), modeling star-tracker lock checks, axis delta-V burns, and sun-pointing safe mode.
- **4.7 Controlled-Environment Agriculture (`precision-greenhouse`):** `@Channel(type: bus)` over `$CBOR` (`aes128`), modeling VPD/CO2 misting, EC fertigation dosing, and blackout shade control.
- **4.8 Live Audio & DMX Stage Lighting (`concert-rig-controller`):** `@Channel(type: network)` over `$OSC` (`vlan_isolated`), modeling DSP brickwall limiters, DMX cue firing, and emergency house lights.

*Note on deployment scope:* All eight packages are validated specifications with interactive workbench previews; physical hardware drivers and contract-only emission (`hdss emit`, planned for `.uio` schemas, `.ulm` typed stubs, and optional `.uim` manifests) are **not** executed by HDSS v0.6 (**hypothetical deployment** beyond specification and lint/pack verification).


## 5. Empirical Validation

**Provenance.** Every measurement in this section was produced end-to-end by `megaliths/hdss/benchmarks/run_validation.py` (master RNG seed `20261226`, Python `3.12.3`, platform `Linux-7.0.0-56-generic-x86_64-with-glibc2.39`), saving raw JSON to `benchmarks/results/hdss_benchmarks.json` and vector SVG figures to `paper/img/`.

### 5.1 Experimental Design

1. **Corpus:** All 8 example packages in `megaliths/hdss/examples/`.
2. **Protocol:** Each package is linted under `--strict` across 5 repeated runs (reporting mean wall-clock milliseconds), packed into fresh temp files (`.aio`, `.min.aio`, `.map`), verified in both source and minified modes, and unminified to `restored.aio` followed by digest verification and byte-exact comparison against the original `.aio`.
3. **Negative Controls:** Three deliberate defect injections verify that lint rejects (a) `XREF008` unmatched payload fields, (b) `UIM006` breakpoint delta violations, and (c) `ULM010` unreachable statements after `exit` under `--strict`.

### 5.2 Artifact Sizes and Compression (Positive Result & Negative Control)

| Package | Members | Source (B) | `.aio` (B) | `.min.aio` (B) | `.map` (B) | `.min+.map` (B) | Min vs `.aio` | Combined vs `.aio` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `web-chat` | 10 | 10,939 | 15,657 | **10,807** | 10,093 | 20,900 | **-30.98%** | +33.49% |
| `hyperscale-infra` | 38 | 38,883 | 53,428 | **32,485** | 32,525 | 65,010 | **-39.20%** | +21.68% |
| `pcb-battery-bms` | 5 | 4,125 | 6,343 | **4,704** | 4,990 | 9,694 | **-25.84%** | +52.83% |
| `bridge-structural-monitor` | 5 | 3,757 | 5,991 | **4,261** | 5,066 | 9,327 | **-28.88%** | +55.68% |
| `infusion-pump-controller` | 5 | 3,886 | 6,128 | **4,410** | 4,957 | 9,367 | **-28.04%** | +52.86% |
| `orbital-thruster-gnc` | 5 | 3,581 | 5,816 | **4,210** | 5,008 | 9,218 | **-27.61%** | +58.49% |
| `precision-greenhouse` | 5 | 3,513 | 5,785 | **4,086** | 4,908 | 8,994 | **-29.37%** | +55.47% |
| `concert-rig-controller` | 5 | 3,408 | 5,654 | **3,993** | 4,827 | 8,820 | **-29.38%** | +56.00% |

*Table 5.1: Exact byte sizes across all 8 HDSS example packages. Source: `benchmarks/results/hdss_benchmarks.json` (seed `20261226`).*

![HDSS artifact size breakdown across all 8 example packages](img/fig5_1_size_breakdown.svg)

*Figure 5.1: Raw `.aio`, standalone `.min.aio`, and combined `.min.aio + .map` byte sizes. Generated by `benchmarks/run_validation.py`.*

**Key finding & negative control:** Standalone `.min.aio` consistently compresses `.aio` by **-25.84% to -39.20%**, with the largest relative saving on the biggest package (`hyperscale-infra`, 38 members). However, when `.min.aio` and `.map` are shipped **together**, the combined payload is **+21.68% to +58.49% larger** than `.aio` across **8/8** packages. Thus, HDSS minification delivers wire savings *only* when the `.map` is held out-of-band.

### 5.3 Pipeline Latency and Verification Results

| Package | `lint --strict` (ms) | `pack` (ms) | `unminify` (ms) | Restored `.aio` (B) | Verify All 3 | Byte-Exact |
| --- | ---: | ---: | ---: | ---: | --- | --- |
| `web-chat` | 17.31 | 23.65 | 3.17 | 12,955 | **PASS** | No |
| `hyperscale-infra` | 47.06 | 88.89 | 18.25 | 44,354 | **PASS** | No |
| `pcb-battery-bms` | 6.20 | 10.71 | 1.21 | 5,475 | **PASS** | No |
| `bridge-structural-monitor` | 5.92 | 10.46 | 1.13 | 5,197 | **PASS** | No |
| `infusion-pump-controller` | 6.42 | 11.68 | 1.16 | 5,327 | **PASS** | No |
| `orbital-thruster-gnc` | 6.30 | 10.82 | 1.16 | 5,066 | **PASS** | No |
| `precision-greenhouse` | 6.22 | 11.83 | 1.14 | 5,052 | **PASS** | No |
| `concert-rig-controller` | 5.66 | 9.74 | 1.10 | 4,863 | **PASS** | No |

*Table 5.2: Pipeline wall-clock latency, restored bundle size, digest verification, and byte-exactness. Source: `benchmarks/results/hdss_benchmarks.json` (seed `20261226`).*

![HDSS pipeline wall-clock latency across all 8 example packages](img/fig5_2_pipeline_latency.svg)

*Figure 5.2: Mean `lint --strict` (5 runs), `pack`, and `unminify` latency in milliseconds. Generated by `benchmarks/run_validation.py`.*

### 5.4 Negative Controls

- `xref008_mismatch_caught`: **`true`** (unmatched `UnknownField` on `$Ping(seq)` raises `XREF008`).
- `uim006_breakpoint_delta_caught`: **`true`** (region redeclaration inside `@breakpoint(narrow)` raises `UIM006`).
- `ulm010_unreachable_after_exit_caught`: **`true`** (statement after `exit` raises `ULM010` under `--strict`).

### 5.5 Negative Results Summary

1. **Map bundling overhead:** Combined `.min.aio + .map` exceeds `.aio` on **8/8** tested packages (`+21.68%` to `+58.49%`).
2. **Non-byte-exact `unminify`:** **0/8** packages round-trip byte-identically because minification strips comments and formatting whitespace before digest recomputation.
3. **Unit test suite:** `pytest` passes **78/78** tests (`megaliths/hdss/tooling/tests/`, including `test_preview_polish.py`, `test_hyperscale_example.py`, `test_raw_input_benchmark.py`, and `test_smol_footprint.py`).

### 5.6 Natural-Language Input Compression and BC2 Codec

To measure compression against plain-English specifications containing zero HDSS syntax or terminology, `benchmarks/raw_input_benchmark.py` compares each package against its paired specification in `benchmarks/raw_input/<slug>.md` across raw HDSS source, legacy `.min.aio` (JSON integer arrays), the compact `BC2` codec (`HDSS/BC2:` built-in grammar dictionary, LEB128 varints, `zlib` level 9, `base64url`), and a `gzip(NL)` sanity baseline.

| Package | Plain NL (B) | HDSS Source (B) | `.min.aio` (B) | `BC2` (B) | `gzip(NL)` (B) | `BC2` vs NL | `BC2` vs `.min.aio` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `pcb-battery-bms` | 5,642 | 4,125 | 4,708 | **2,314** | 2,158 | **-59.0%** | **-50.9%** |
| `bridge-structural-monitor` | 4,268 | 3,757 | 4,265 | **2,070** | 1,756 | **-51.5%** | **-51.5%** |
| `orbital-thruster-gnc` | 4,006 | 3,581 | 4,210 | **2,014** | 1,613 | **-49.7%** | **-52.2%** |
| `precision-greenhouse` | 3,852 | 3,513 | 4,090 | **1,962** | 1,573 | **-49.1%** | **-52.0%** |
| `concert-rig-controller` | 3,745 | 3,408 | 3,997 | **1,950** | 1,542 | **-47.9%** | **-51.2%** |
| `infusion-pump-controller` | 4,065 | 3,886 | 4,414 | **2,206** | 1,681 | **-45.7%** | **-50.0%** |
| `hyperscale-infra` | 21,890 | 37,968 | 31,770 | **12,214** | 6,258 | **-44.2%** | **-61.5%** |
| `web-chat` | 6,955 | 10,939 | 10,811 | **4,174** | 2,325 | **-40.0%** | **-61.4%** |

*Table 5.3: Plain-English specification bytes versus HDSS source, legacy `.min.aio`, compact `BC2`, and `gzip(NL)`. Source: `benchmarks/results/raw_input_benchmark.json`.*

![Natural language specification versus HDSS source, .min.aio, and gzip(NL)](img/fig5_3_raw_input_compression.svg)

*Figure 5.3: Byte-size comparison across all 8 plain-English specifications. Generated by `benchmarks/raw_input_benchmark.py`.*

Across all **8/8** examples, `BC2` reduces size by **-40.0% to -59.0%** relative to plain-English specifications and **-50.0% to -61.5%** relative to legacy `.min.aio`. On all 6 single-surface domain examples, uncompressed HDSS source itself is already smaller than plain English (`-4.4%` to `-26.9%`). On multi-file packages (`web-chat`, `hyperscale-infra`), `gzip(NL)` remains smaller than `BC2` because `BC2` carries per-file structure and typed identifiers rather than entropy-coding prose alone.


## 6. Mathematical Proofs

### 6.1 Subset Isolation Eliminates Cross-Grammar Ambiguity

**Intuitive Explanation:** Because each subset extension is parsed by a disjoint grammar, introducing a new operator in `.uio` cannot break parsing of existing `.ulm` or `.uim` files.

**Lemma 6.1 (Parser Independence):** Let $G_L, G_I, G_U$ be the parsers for `.ulm`, `.uio`, and `.uim` respectively, operating on disjoint member partitions $L, I, U$ of package $P$. Any grammar extension to $G_I$ that preserves its accepted token language on previously valid `.uio` inputs leaves the parse results of every file in $L \cup U$ invariant.

**Proof:**

1. `lint_package()` dispatches files strictly by extension/subdirectory: `package.ulm_files` to `parse_ulm_file()`, `package.uio_files` to `parse_uio_file()`, and `package.uim_files` to `parse_uim_file()`.
2. No subset parser imports or consults the token table of another subset (`parse/uio/grammar.lark` is used solely by UIO; UIM uses `parse/uim/parse.py`; ULM uses `parse/ulm/parse.py`).
3. Therefore, modifying $G_I$ has zero effect on the parse trees or syntax diagnostics produced for any $\ell \in L$ or $u \in U$. *Q.E.D.*

### 6.2 Underscore-Normalized Field Parity is an Equivalence Relation on Naming Styles

**Intuitive Explanation:** Normalizing field identifiers by lowercasing and removing underscores ensures `PascalCase`, `camelCase`, and `snake_case` spellings of the same logical field map to the same canonical key.

**Lemma 6.2 (Normalization Equivalence):** Let $\nu(s)$ denote `s.lower().replace("_", "")`. The relation $a \sim b \iff \nu(a) = \nu(b)$ is an equivalence relation on identifier strings.

**Proof:**

1. **Reflexivity:** $\nu(a) = \nu(a)$ for all $a$.
2. **Symmetry:** If $\nu(a) = \nu(b)$, then $\nu(b) = \nu(a)$.
3. **Transitivity:** If $\nu(a) = \nu(b)$ and $\nu(b) = \nu(c)$, then $\nu(a) = \nu(c)$.
4. Hence `FriendId` $\sim$ `friend_id` $\sim$ `friendId` (all map to `"friendid"`), while genuinely distinct fields such as `UnknownField` and `seq` remain separated and trigger `XREF008` (verified in Section 5.4). *Q.E.D.*

### 6.3 Out-of-Band Minification Break-Even Condition

**Intuitive Explanation:** Shipping `.min.aio` saves bandwidth whenever the map is already held by the receiver (or amortized across multiple transmissions), whereas shipping `.min.aio + .map` together saves bytes only if map overhead is smaller than the saved bytes.

**Theorem 6.3 (Wire Break-Even):** Let $A = |\text{aio}|$, $M = |\text{min.aio}|$, and $K = |\text{map}|$. Sending the same package $t \ge 1$ times over a link where the receiver caches the `.map` after transmission 1 saves bandwidth relative to sending `.aio` $t$ times if and only if:

$$t \cdot M + K < t \cdot A \iff t > \frac{K}{A - M}$$

**Proof:**

1. Repeated source-bundle transmission costs $t \cdot A$ bytes.
2. Cached-map transmission costs $K$ bytes once plus $M$ bytes per transfer, totaling $t \cdot M + K$.
3. When $A > M$, $t \cdot M + K < t \cdot A \iff K < t(A - M) \iff t > K / (A - M)$.
4. For `hyperscale-infra` ($A = 53{,}428$, $M = 32{,}485$, $K = 32{,}525$), $K / (A - M) = 32{,}525 / 20{,}943 \approx 1.55$, so net savings begin on the **2nd** transmission ($t \ge 2$). For $t = 1$ (bundled), $M + K = 65{,}010 > A$ (**+21.68%** overhead, matching Table 5.1). *Q.E.D.*

### 6.4 Digest Tamper Detection

**Intuitive Explanation:** Every member body and the aggregate manifest commit to SHA-256 digests, so any single-bit modification to a member or manifest breaks verification.

**Lemma 6.4 (Collision-Resistant Verification):** Under SHA-256 collision resistance, modifying any byte of a member record or `.map` coupling string causes `verify_package()` to emit a digest-mismatch error (`AIO005`/`AIO010`).

**Proof:**

1. `verify_package()` recomputes `member_digest(record.body)` for every member and compares against the manifest table, then recomputes `root_digest` over the ordered member digest list.
2. When `--map` is provided, it recomputes `container.aio_digest()` and compares against `hdss_map.aio_digest`.
3. Any change to a member body, ordering, or `.map` pairing alters the corresponding SHA-256 digest with overwhelming probability. *Q.E.D.*


## 7. Discussion

### 7.1 Limitations

#### 7.1.1 Scenarios with Suboptimal Performance
When a package is transmitted **only once** alongside its `.map` file, combined `.min.aio + .map` is **+21.68% to +58.49% larger** than source `.aio` across all 8 tested packages (Table 5.1). In one-shot archival scenarios where receivers do not cache `.map` files, plain `.aio` (or standard external compression such as gzip/zstd) is strictly smaller.

#### 7.1.2 Implementation Challenges
- **`hdss emit` is planned (contract-only), not yet implemented:** HDSS v0.6 covers linting, packing, minifying, verifying, unpacking, and interactive preview. Because AI agents are better suited to writing idiomatic application code than rigid full-program templates, `hdss emit` is scoped to deterministic contracts only: `.uio` wire/protocol schemas, `.ulm` typed handler stubs (no body codegen), and optional `.uim` route/slot manifests.
- **ULM parser breadth:** ULM uses regex symbol extraction plus a targeted AST for circuit linting rather than a full general-purpose CFG/SSA compiler; deeply nested expressions outside the supported grammar are not analyzed.
- **Substring fallback in `_field_satisfies_schema`:** While underscore normalization resolves `PascalCase` vs `snake_case`, the substring fallback (`ulm_norm in schema_norm or schema_norm.startswith(ulm_norm)`) can accept abbreviated names such as `User` matching `username`, which may mask typos in stricter schemas.

#### 7.1.3 Performance Trade-offs
Minification strips comments and whitespace for compactness, trading away byte-for-byte round-trip fidelity (`byte_exact_roundtrip == false` on 8/8 packages). The unminified `restored.aio` remains fully valid and digest-verified with matching `@manifest` record headers.

#### 7.1.4 Robustness to Multi-File Packages
`merge_uim_symbols()` merges all `.uim` surfaces in a package so every surface participates in `XREF004`–`XREF006` and `presentation.yaml` token checks (verified by `test_lint_package_checks_non_last_uim_file`).

### 7.2 Theoretical & Practical Implications

HDSS demonstrates that **domain-neutral cross-markup anchoring** works cleanly beyond web apps: the exact same CLI validated PCB CAN buses, Modbus structural sensors, HL7 infusion pumps, CCSDS spacecraft links, CBOR greenhouse buses, OSC stage lighting, and a 12-plane cloud control plane without changing a single line of the parser.

### 7.3 Comparison with Existing Approaches

Compared qualitatively (not empirically benchmarked against external compilers) with Protobuf/OpenAPI (wire-only), Terraform/Bicep (infrastructure-only), and Figma/Storybook (UI-only), HDSS trades deep single-domain codegen maturity for **unified cross-layer referential integrity** inside a single verifiable bundle.

### 7.4 Integration with Existing Methods

HDSS packages compose with external toolchains by treating `target.overlay.yaml` and `environment.sealed.yaml` as out-of-band inputs at emit time, while keeping `.aio` strictly environment-agnostic and commit-safe.


## 8. Conclusion

HDSS v0.6 provides an isolated three-subset specification model (ULM, UIO, UIM), a digest-verified bundle format (AIO), dictionary-encoded wire minification, and an interactive workbench preview with live ULM guard validation and execution tracing.

All empirical claims derive from `megaliths/hdss/benchmarks/run_validation.py` (seed `20261226`, saved in `benchmarks/results/hdss_benchmarks.json`):

1. **Cross-domain validity:** **8/8** example packages (spanning cloud, web, PCB, civil engineering, biomedical, aerospace, agriculture, and live audio/DMX) pass `hdss lint --strict` with zero diagnostics.
2. **Wire compression vs. negative control:** Standalone `.min.aio` shrinks bundles by **-25.84% to -39.20%** vs `.aio`, while shipping `.min.aio + .map` together is **+21.68% to +58.49% larger**; Theorem 6.3 shows break-even on the 2nd cached transfer for `hyperscale-infra`.
3. **Defect detection:** All **3/3** negative controls (`XREF008`, `UIM006`, `ULM010`) are caught accurately.
4. **Semantic reversibility:** **8/8** packages pass `verify` after `unminify`, with **0/8** byte-exact due to comment/whitespace stripping.
5. **Fast local tooling:** `lint --strict` runs in **5.66–47.06 ms** and `pack` in **9.74–88.89 ms** across the entire corpus; the unit suite passes **78/78** tests.
6. **Plain-English compression (`BC2`):** Against full plain-English specifications containing zero HDSS syntax, the compact `BC2` codec shrinks all **8/8** examples by **-40.0% to -59.0%** (`-50.0% to -61.5%` smaller than legacy `.min.aio`).

Taken together with the limitations in Section 7 (most notably that contract-only `hdss emit` is planned but not yet implemented), HDSS v0.6 is a verified foundation for specification, cross-layer linting, digest-pinned packaging, and interactive workbench preview.


## 9. Moving Forward

### 9.1 Future Research Directions

- **Contract-Only Emitters (`hdss emit`):** Implement deterministic emitters restricted to drift-prone boundaries rather than full-program templates: `.uio` wire/protocol schemas (`.proto`, C headers for CAN/Modbus frames, TS/Python/Go structs, opcode tables), `.ulm` typed event/handler stubs (no body codegen), and optional `.uim` route/slot ID manifests. AI agents then implement idiomatic business logic inside those compiler-checked contracts.
- **Strict Field Matching Mode:** Add a `--strict-fields` flag disabling the substring fallback in `_field_satisfies_schema()` so only exact normalized equality ($\nu(a) = \nu(b)$) passes `XREF008`.
- **Full ULM Control-Flow Graph:** Extend the regex/AST circuit analyzer to full CFG/SSA form covering loops, inter-procedural calls, and numeric range invariants.

### 9.2 Potential Extensions and Applications

- **Lossless Source Format Mode:** Optional whitespace/comment sidecar for byte-exact `unminify` archival.
- **External Map Compression:** Evaluate zstd/brotli compression of `.map` and `.aio` side-by-side in future benchmark revisions.
- **Live Backend Bridge in Preview:** Allow `hdss preview` to proxy validated trigger dispatches to a local HTTP/WebSocket mock server rather than pure in-browser simulation.

### 9.3 Related Work

HDSS builds on classical ideas from interface definition languages [1, 2], content-addressed packaging and cryptographic hashing [3], parsing expression grammars [4], and dictionary-based compression [5]. HDSS's contribution is not any individual parsing or hashing primitive, but the **composition of three isolated domain markups with cross-layer anchor verification and emit-time overlay separation** inside a single agnostic bundle.


## 10. Appendix A: Speculative Extensions

**Status notice.** Everything in this appendix is **speculative and untested**. No accuracy, latency, compression, or safety numbers are reported because none have been measured. Promotion out of this appendix requires a seeded benchmark script, saved JSON results, and an explicit negative control.

- **A.1 Hardware-in-the-Loop (HIL) Preview Bridge:** Streaming live CAN/Modbus/serial frames into `hdss preview` to visualize real sensor states against `.uim` guards. *Screening condition:* viable only if frame rates remain bounded below browser DOM repaint budgets; high-frequency RF/DSP waveforms would require decimation.
- **A.2 Formal SMT Verification of ULM Guards:** Translating ULM circuit constraints into SMT-LIB (e.g., Z3) to prove mutual exclusion of destructive actions and reachability of safe-mode states. *Screening condition:* effective for finite/linear guard domains; may fail to terminate cleanly on opaque external service predicates.
- **A.3 Multi-Model Synthesis Round-Trips:** Measuring whether constraining LLM code edits to HDSS subsets reduces cross-layer hallucination rates relative to free-form multi-file edits. *Screening condition:* requires a blinded benchmark suite with matched token budgets and negative controls.


## 11. Algorithm Implementation Reference

### Reference Implementation Mapping

| Paper Stage / Concept | Real Repository Path & Symbol |
| --- | --- |
| Package discovery | `tooling/hdss/manifest/discover.py`: `discover_package()` |
| ULM parser & symbols | `tooling/hdss/parse/ulm/parse.py`: `parse_ulm()`, `ast.py` |
| UIO parser (Lark PEG) | `tooling/hdss/parse/uio/grammar.lark`, `parse.py`: `parse_uio()` |
| UIM parser (block) | `tooling/hdss/parse/uim/parse.py`: `parse_uim()` |
| Multi-file symbol merge | `tooling/hdss/symbols/merge.py`: `merge_ulm_symbols()`, `merge_uio_symbols()`, `merge_uim_symbols()` |
| Cross-markup lint (`XREF001`–`008`) | `tooling/hdss/lint/cross.py`: `lint_cross()`, `_field_satisfies_schema()` |
| ULM circuit lint (`ULM010`–`015`) | `tooling/hdss/lint/ulm_circuit.py`, `analysis/ulm_circuit/analyze.py` |
| AIO pack & verify | `tooling/hdss/aio/pack.py`: `pack_package()`, `verify.py`: `verify_package()` |
| Bytecode dict codec | `tooling/hdss/minify/dict_codec.py`, `minify.py`, `restore.py`: `unminify_aio()` |
| Preview contracts & workbench | `tooling/hdss/preview/contracts.py`: `extract_event_contracts()`, `server.py`, `templates/*.j2` |
| Benchmark runner | `benchmarks/run_validation.py` |

### 11.1 Core Lint & Cross-Reference Pipeline

```text
// Input: package directory P, flag strict (bool)
// Output: diagnostics list D
function lint_package(P, strict):
    pkg = discover_package(P)                    // excludes emit-time overlays
    D = []
    for f in pkg.ulm_files: D += lint_ulm(parse_ulm(f))
    D += lint_ulm_circuit(pkg, strict=strict)    // promotes ULM010-014 if strict
    for f in pkg.uio_files: D += lint_uio(parse_uio(f))
    for f in pkg.uim_files: D += lint_uim(parse_uim(f))
    if pkg.presentation:
        D += lint_presentation(pkg.presentation, union_uim_tokens(pkg))
    idx = PackageIndex(
        ulm=merge_ulm_symbols(pkg),
        uio=merge_uio_symbols(pkg),
        uim=merge_uim_symbols(pkg),              // merges ALL .uim surfaces
        domains=package_domains(pkg),
        services=schema_services(pkg),
    )
    D += lint_cross(idx)                         // XREF001-XREF008
    return D
```

### 11.2 Current API & Parity Notes

- `record_metadata_for_path("@manifest")` returns `("manifest", None, None)`, matching `build_container_from_members()` with no `grammar` header on `@manifest`.
- `_field_satisfies_schema(ulm_field, schema_fields)` normalizes via `lower().replace("_", "")` before equality/substring checks.
- `hdss preview` uses `server.serve_forever()` (multi-request HTTP server) and derives guard validation and execution tracing strictly from `logic/*.ulm` and `io/*.uio`.
- `hdss emit` is **planned (contract-only)** and **not implemented** in v0.6.


## 12. References

1. Google. *Protocol Buffers Language Guide (proto3).* https://protobuf.dev/ (Classical schema-driven wire serialization IDL.)
2. OpenAPI Initiative. *OpenAPI Specification v3.1.* https://spec.openapis.org/oas/v3.1.0.html (HTTP/JSON contract specification format.)
3. National Institute of Standards and Technology (NIST). *FIPS PUB 180-4: Secure Hash Standard (SHS).* 2015. (SHA-256 cryptographic digest used for AIO member and root integrity.)
4. Ford, B. *Parsing Expression Grammars: A Recognition-Based Syntactic Foundation.* ACM POPL, 2004. (Theoretical foundation for Lark PEG used in UIO parsing.)
5. Ziv, J., and Lempel, A. *A Universal Algorithm for Sequential Data Compression.* IEEE Transactions on Information Theory, 23(3):337–343, 1977. (Classical dictionary-coding lineage informing token-table minification.)
6. Shinan, E. *Lark: A Modern Parsing Library for Python.* https://github.com/lark-parser/lark (Runtime PEG parser for `.uio`.)

### Notes on Positioning

- HDSS claims **no priority** over PEGs, SHA-256 hashing, dictionary compression, or interface definition languages; those are classical foundations.
- Comparisons with Protobuf, OpenAPI, Terraform, and UI design tools in Section 7.3 are **qualitative** only; no external-tool benchmark is claimed in Section 5.


## 13. Changelog

### v0.6.0 (December 27, 2026)

- Added the compact `BC2` codec (`HDSS/BC2:` built-in grammar dictionary, LEB128 varints, `zlib` level 9, `base64url`), reducing `.min.aio` by **-50.0% to -61.5%** across all 8 examples.
- Added `surface_defaults` inheritance in `presentation.yaml` and bare `? .field` truthy guard shorthand in preview contract extraction.
- Added plain-English `benchmarks/raw_input/*.md` specifications and `benchmarks/raw_input_benchmark.py` (`BC2` is **-40.0% to -59.0%** smaller than full plain-English specs across all 8/8 examples; Section 5.6).
- Added `AGENTS.md` and **The Three Languages at a Glance** in `README.md`.
- Clarified HDSS's role as **pre-code code**: AI agents write HDSS to plan and lock down the system before writing real code, while keeping it easy for humans to read and review (and prefilling glue/contract code for deterministic implementation). Roadmapped `hdss emit` as contract-only (`.uio` wire schemas, `.ulm` typed stubs without body codegen, optional `.uim` manifests).

### v0.5.0 (December 26, 2026)

- First public standalone release (`Perturbarium/HDSS`), dual-licensed (`Apache-2.0` code, `CC BY 4.0` docs).
- Shipped the Python CLI (`lint --strict`, `pack`, `verify`, `unminify`, `unpack`, `preview`), HDSS Studio preview workbench, 8 cross-domain example packages, seeded benchmark suite, and Rev 90 paper.


*Assembled from modular files in `paper/sections/` by `scripts/genpaper.sh`. Numeric benchmarks: `benchmarks/run_validation.py` (seed `20261226`).*
