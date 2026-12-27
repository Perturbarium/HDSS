# AIO — Agnostic Intent Object

**Parent:** [HDSS](HDSS.md)  
**Version:** 1.0.0  
**Status:** Normative (distribution layer)

---

## 1. Abstract

An **AIO** is a **plain-text, self-describing bundle** of HDSS intent. Two artifacts ship together:

| File | Role |
|------|------|
| `PKG.aio` | Delimiter-separated records — every package member |
| `PKG.map` | Unminify map — paired basename; stub at pack, full after minify |

No JSON. No directory wire format. No zip.

AIO is **agnostic**: no `target.yaml`, no secrets, no emit-time overlays.

---

## 2. Design Laws

| Law | Meaning |
|-----|---------|
| **Plain text** | UTF-8; `cat` readable |
| **Two files** | `.aio` + `.map` always emitted by `hdss pack` |
| **Paths in headers** | `path: logic/game_auth.ulm` — not filesystem nesting |
| **Integrity-first** | Per-record `digest: sha256:`; fail closed on mismatch |
| **Subset isolation** | `ulm`, `uio`, `uim` never merge operator namespaces |

---

## 3. Physical Container

### 3.1 `.aio` record

**Source wire** (post-pack, post-unminify):

```text
<<<HDSS/RECORD>>>
path: logic/game_auth.ulm
subset: ulm
grammar: ulm/1
encoding: source
digest: sha256:abc…
<<<HDSS/BODY>>>
<Domain:GameAuthSystem>
…
<<<HDSS/END>>>
```

**Minified wire** (post-`hdss minify` — compact delimiters, single-line body):

```text
<<R>>
path: logic/game_auth.ulm
subset: ulm
grammar: ulm/1
encoding: minified
digest: sha256:abc…
<<B>>
(DOM:GAS2)(CEV:RL2)]->{…}
<<E>>
```

See [BYTECODE.md](BYTECODE.md) §1 for the full delimiter matrix.

**Record order:** `@manifest` → `logic/*.ulm` → `io/*.uio` → `interface/*.uim` → `presentation.yaml` → `environment.schema.yaml`

### 3.2 `@manifest` body (text)

```text
aio_version: 1
hdss_spec_version: 0.6.0
package_id: urn:hdss:game-auth@1.0.0
created_at: 2026-09-14T09:43:00Z
root_digest: sha256:…

member: logic/game_auth.ulm
member: io/game_auth.uio
…

domain: GameAuthSystem
service: Database

anchor: anchor.login.request
  ulm: [ClientEvent:RequestLogin]   # wire; library packages use [Event:...]
  uio_frame: ::0x01
  uio_schema: $LoginRequest
  uim_slots: username,password,submit
```

Indented lines continue the previous `anchor:` block.

### 3.3 `.map` (paired)

Stub at pack:

```text
<<<HDSS/MAP>>>
package_id: urn:hdss:game-auth@1.0.0
aio: game_auth.aio
aio_digest: sha256:…
<<<HDSS/MAP/END>>>
```

After minify: add `MAP/RECORD`, `MAP/SOURCE` (normative for unminify), optional `MAP/SYMBOL`.

See [BYTECODE.md](BYTECODE.md) for minified body rules and verify matrix.

---

## 4. Digests

Per-record `digest` = `sha256:` over raw body bytes.

`root_digest` in `@manifest` = `sha256:` over member digest hex values (no prefix), joined by newline, in record order excluding `@manifest`.

---

## 5. Agnostic vs emit-time

| Inside AIO | Outside (emit-time) |
|------------|---------------------|
| `.ulm`, `.uio`, `.uim`, YAML manifests | `target.yaml` |
| `@manifest` anchors + ontology | `environment.sealed.yaml` |

```text
hdss emit game_auth.aio --map game_auth.map --target target.yaml --env environment.sealed.yaml
```

(`hdss emit` is not yet implemented. It is roadmapped as contract-only: `.uio` wire/protocol schemas, `.ulm` typed handler stubs without body codegen, and optional `.uim` route/slot manifests. AI agents implement the real logic inside those compiler-checked boundaries.)

---

## 6. Lifecycle

```text
Author directory
    │
    ▼
hdss pack -o game_auth  →  game_auth.aio + game_auth.map
    │
    ▼
hdss minify game_auth.aio  →  minified bodies + full .map
    │
    ▼
hdss verify game_auth.aio --map game_auth.map
    │
    ▼
hdss unminify game_auth.aio --map game_auth.map
```

---

## 7. Diagnostics

| Code | Meaning |
|------|---------|
| `AIO001` | Member digest mismatch |
| `AIO002` | Root digest mismatch |
| `AIO003` | Anchor unresolved |
| `AIO004` | Forbidden member |
| `AIO005` | Missing required member |
| `AIO006` | Unknown `aio_version` |
| `AIO007` | Malformed record |
| `AIO008` | Record digest mismatch |
| `AIO009` | Missing `@manifest` |
| `AIO010` | `.map` aio_digest mismatch |
| `AIO011` | `--map` required for minified unpack |

---

## 8. Conformance fixture

[examples/game-auth/](../examples/game-auth/) — `game_auth.aio` + `game_auth.map` (minified wire; regenerate with `hdss pack` then `hdss minify`).

---

## Related

- [BYTECODE.md](BYTECODE.md) — compressed form
- [HDSS.md](HDSS.md) — paradigm
- [examples/game-auth.md](../examples/game-auth.md) — walkthrough
