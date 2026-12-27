# High-Density Semantic Scripting (HDSS)

A development paradigm that decouples intent from target architecture. HDSS is **not** a single markup language — it is a **manifest package** and compilation model built from isolated semantic subsets, each with its own file extension, operator lexicon, and linter.

---

## 1. Abstract

Traditional software development is bottlenecked by syntactic boilerplate, environmental configuration, and language-specific abstractions. HDSS establishes an unambiguous, highly dense source of truth by composing specialized markups:

| Subset | File | Responsibility | Spec |
|--------|------|----------------|------|
| **ULM** | `.ulm` | Logic, state, events, transitions | [ULM.md](ULM.md) |
| **UIO** | `.uio` | IO contracts — network, bus, signal, PCB | [UIO.md](UIO.md) |
| **UIM** | `.uim` | Layout topology, roles, affordances | [UIM.md](UIM.md) |

Supporting manifests bind tokens, infrastructure, and emit targets. They are not alternate syntaxes for ULM/UIO/UIM:

| Manifest | When | Purpose |
|----------|------|---------|
| `presentation.yaml` | Authoring / AIO | Token skin for UIM |
| `environment.schema.yaml` | Authoring / AIO | Service slot declarations (no secrets) |
| `target.yaml` | Emit-time overlay | Client/server language and runtime |
| `environment.sealed.yaml` | Emit-time overlay | Credentials and connection strings |

When fed a complete package, an AI synthesis engine acts as a **deterministic compiler** — not a heuristic UI or logic generator.

---

## 2. Single-Engine Architecture

HDSS operates across a spectrum of semantic density:

1. **Loose input** — natural language, engineering notes.
2. **Structured shorthand** — `.ulm`, `.uio`, `.uim` source files; each parsed by its **own grammar**.
3. **Minified** — densest markup per subset (`encoding: minified`); each segment stands alone, concatenated for transfer, never merged into one operator namespace.

**Critical rule:** Operators are **not shared** across subsets. `::` in UIO is a frame ID; `&` in UIM is a slot. `?` in ULM is a query; `?` in UIM is a visibility guard. Same glyph, different grammars, different files — parsers must not cross-contaminate.

---

## 3. Subset Specifications

Each subset is self-contained:

- [Universal Logic Markup (ULM)](ULM.md)
- [Universal IO Markup (UIO)](UIO.md)
- [Universal Interface Markup (UIM)](UIM.md)

Do not apply UIO operators when authoring UIM, or ULM transition syntax when authoring UIO.

---

## 4. Manifest Package

A compilable HDSS project contains:

```
project/
├── logic/*.ulm                  # ULM — behavior
├── io/*.uio                     # UIO — channels, frames, routes
├── interface/*.uim              # UIM — layout
├── presentation.yaml            # Token skin for UIM
├── environment.schema.yaml      # Ontology → provider slots (agnostic)
├── target.yaml                  # Emit-time — language / runtime
└── environment.sealed.yaml      # Emit-time — secrets
```

For portable, context-free distribution, pack into an [AIO](AIO.md) bundle. Agnostic AIO excludes `target.yaml` and secrets; those are emit-time overlays. Reference fixture: [examples/web-chat/](../examples/web-chat/).

### `presentation.yaml`

Maps semantic tokens (`$accent`, density scales, role styling) to target-resolved values. Structure stays in `.uim`.

### `environment.schema.yaml`

Declares `<Service:...>` slots and provider kinds (Redis, Argon2, JWT, etc.) without secrets. Packed into agnostic AIO bundles.

### `environment.sealed.yaml`

Emit-time overlay with credentials, connection strings, and secret refs. Never packed into AIO.

### `target.yaml`

Declares client/server language, runtime, concurrency, and IO emit constraints.

---

## 5. ULM event kinds (wire vs library)

ULM scopes behavior with **named events**. Three kinds exist; use only what the package models:

| Kind | When to use |
|------|-------------|
| `[Event:Name]` | **Default** — domain logic, libraries, batch jobs, integrator actions. No client/server roles implied. |
| `[ServerEvent:Name]` | Inbound handler on the **server side** of a wire channel (socket accepted, packet received). |
| `[ClientEvent:Name]` | Initiator on the **client side** of a wire channel (user login request, socket env offer). |

**Library packages** (`@Channel(type: library)` in UIO): capability contracts are `::operation` + `$Schema` frames. Ingress/`[ServerEvent:...]` are **optional** — most libraries ship catalogs only and express behavior with `[Event:...]` in ULM. Do not invent Server/Client events for a library.

**Wire packages** (`@Channel(type: network)`, etc.): use `[Ingress:...]` to route `::frames` to `[ServerEvent:...]` / `[ClientEvent:...]` as appropriate. See [web-chat](../examples/web-chat.md).

Reference library layout: [library-package.md](../examples/library-package.md).

---

## 6. Cross-Markup Anchoring

HDSS links subsets **by name reference**, not by shared operators:

| Link | Mechanism |
|------|-----------|
| UIO → ULM | Optional `[Ingress]` routes `::frame` to `[ServerEvent:...]`, `[ClientEvent:...]`, or `[Event:...]` |
| ULM → UIO | `[Payload:Type]` must match `$Type` schema (wire payloads) |
| UIM → ULM | `!Affordance(on: [Event:...]` or `[ClientEvent:...])`, `bind: <Domain:...>.field` |
| UIM → presentation | `$token` references in `.uim` resolve in `presentation.yaml` |

Cross-markup lint merges **all** `logic/*.ulm` and `io/*.uio` members; UIM binds may reference any declared `<Domain:...>`.

The compiler verifies anchors at synthesis time. Broken cross-refs fail the build.

**Examples:** [web-chat](../examples/web-chat.md) (wire) · [library-package](../examples/library-package.md) (library)

---

## 7. System Execution Model

### 6.1 Minified form

**Minified** markup is HDSS at maximum density — compact wire and bodies that stand alone: no verbose delimiters, no dependence on authoring layout. Each subset compresses independently; combined transfer does **not** unify operator namespaces:

```text
[UIM segment][ULM segment][UIO segment]
```

UIM segment (abbreviated):

```text
(SRF:GAL)(RG:LS)>Stk(V,ctr,str){&un!Fld(bd:DOM:GA.un),&sb!Pri(on:EV:LPREQ)"Sign In"}...}
```

ULM + UIO segments: see [ULM §6](ULM.md#6-compressed-form-ulm-segment), [UIO §7](UIO.md#7-compressed-form-uio-segment).

### 6.2 Compilation Pipeline

Input: `.ulm` + `.uio` + `.uim` + `presentation.yaml` + `environment.schema.yaml` (+ emit-time `target.yaml` and `environment.sealed.yaml`).

1. **Per-grammar parse** — each file extension invokes its own lexer/parser; no operator bleed.
2. **Semantic anchoring** — cross-ref table links events, payloads, frames, slots, bindings.
3. **Subset-specific injection** — channel rules from UIO; layout invariants from UIM; service bindings from environment.
4. **Formal verification** — invariants tested per ULM; structural isomorphism tested per UIM; schema parity tested per UIO.
5. **Target emit** — disposable platform code synthesized under `target.yaml` constraints.

### 6.3 Reference Tooling

Python CLI at [tooling/](../tooling/) implements steps 1–4 plus UIM preview:

| Command | Pipeline step |
|---------|---------------|
| `hdss lint` | Parse, per-subset lint, cross-ref validation, ULM circuit analysis |
| `hdss pack` | Build `BASENAME.aio` + paired `BASENAME.map` (plain text) |
| `hdss minify` | Densest markup + minified wire; populate `.map` with `MAP/SOURCE` |
| `hdss unminify` | Restore source bodies from `.map`; rewrite `@manifest` digests |
| `hdss verify` | Recompute digests; fail closed on mismatch (`--map` for minified) |
| `hdss unpack` | Extract members to a directory (`--map` required for minified) |
| `hdss preview` | Render UIM topology with `presentation.yaml` tokens |
| `hdss emit` | *(planned, contract-only: wire schemas, typed stubs, route/slot manifests; AI agents write bodies)* |

Install and usage: [tooling/README.md](../tooling/README.md). AI synthesis reference: [README.ai.md](README.ai.md).

---

## 8. Conclusion

HDSS shifts development away from syntax maintenance. Logic, IO, and layout are authored in **separate, lintable markups** with **separate operator lexicons**. Platform implementations become disposable output; intent remains in the manifest package.

---

## Related

- [README.ai.md](README.ai.md) — AI synthesis reference
- [tooling/README.md](../tooling/README.md) — Python CLI
- [AIO.md](AIO.md) — agnostic intent bundle format
- [BYTECODE.md](BYTECODE.md) — compressed form and minified wire
- [web-chat example](../examples/web-chat.md) — annotated walkthrough
- [web-chat fixture](../examples/web-chat/) — AIO conformance package
