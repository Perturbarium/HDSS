# HDSS: AI Synthesis Instructions

**High-Density Semantic Scripting** — Deterministic compilation from intent to platform code. This document is the reference for AI-driven code generation using HDSS.

---

## Core Principle

HDSS decouples **intent** (logic, IO, layout) from **target architecture** (language, runtime, framework). You synthesize complete applications from three isolated, lintable markup languages, each with its own operator lexicon and grammar. **Operators are not shared** across subsets — same symbol may mean different things in different files.

---

## Architecture Overview

```
HDSS Manifest
│
├── logic/*.ulm               (ULM: Universal Logic Markup)
├── io/*.uio                  (UIO: Universal IO Markup)
├── interface/*.uim           (UIM: Universal Interface Markup — one or more surfaces)
│
├── presentation.yaml         (Token → rendered value mapping)
├── environment.schema.yaml   (Service slot declarations — agnostic; packed into AIO)
├── target.yaml               (Emit-time overlay — language, runtime, emit constraints)
└── environment.sealed.yaml   (Emit-time overlay — credentials and secrets)
```

Emit-time overlays ship as `.example` templates in fixtures (e.g. `target.overlay.yaml.example`) and are copied to `target.yaml` / `environment.sealed.yaml` at emit time. They are **never** packed into an agnostic AIO.

### Compilation Pipeline

```
Input (ULM + UIO + UIM + YAML)
  ↓
1. Per-grammar parse (no operator bleed)
  ↓
2. Semantic anchoring (cross-ref validation)
  ↓
3. Subset-specific injection
  ↓
4. Formal verification
  ↓
5. Target emit (disposable platform code)
```

---

## Subset 1: ULM (Universal Logic Markup)

**File extension:** `.ulm`  
**Scope:** Application behavior — state, events, conditions, mutations, transitions.  
**What it defines:** What the app does and when.

### Operators (ULM Only)

| Operator | Name | Meaning | Example |
|----------|------|---------|---------|
| `#` | Comment | Ignored by compiler | `# TODO: add retry logic` |
| `<Domain:Name>` / `<Entity:Name>` | Ontology | Binds token to domain model or global type | `<Domain:WebChatSystem>` |
| `[Scope:Name]` | Scope | Event, payload, or localized data block | `[Event:LoadProfile]`, `[ClientEvent:RequestLogin]`, `[Payload:LoginRequest]` |
| `?` | Query | Lookup, condition check, data request | `? .username != ""` |
| `!` | Mutation | Side effect, service call, state change | `! <Service:Crypto>.HashPassword(...)` |
| `->` | Pipe | Pass evaluated value to downstream context | `! ... -> $hashed_password` |
| `=>` | Transition | Event condition boundary → consequence block | `} => {` |
| `~` | Fallback | Failure / else path for evaluated operation | `} ~ { (else) }` |
| `$name` | Binding | Local result of upstream evaluation | `$hashed_password`, `$account_record` |

### Structural Rules

1. **Every file opens with a root domain:** `<Domain:MySystem>`
2. **Optional `const` and `enum` declarations:** Declare numeric/policy thresholds in `const { MAX_TEMP_C = 8.0 }` and domain enum registries in `enum CircuitState { Closed, Open, HalfOpen }` so `hdss lint` validates `<CircuitState:...>` variants (`ULM005`) and numeric bounds.
3. **Events are scoped:** `[Event:Name]` (library/domain default), or `[ClientEvent:Name]` / `[ServerEvent:Name]` **only on wire packages**
4. **Conditions use `?` and numeric comparisons:** One predicate per `?` line (no `&&`/`||`, rejected with `ULM004`); branch heads support `==`, `!=`, `<`, `<=`, `>`, `>=` on `.field` and `$binding.field`; early exit with `exit`; `~ { ... }` attaches to a branch or event handler body.
5. **Service calls use ontology refs:** `!<Service:Name>.Method(...)`
6. **Payloads must exist in UIO:** `[Payload:Type(...)]` must match `$Type` schema in `.uio`

### Lint Rules

- Every `!` mutation targets a declared ontology or service binding.
- Every `[Payload:...]` must be satisfiable by matching UIO `$` schema.
- Every `~` fallback pairs with a preceding conditional branch or event handler body.
- No spatial, typographic, or frame-ID vocabulary (`ULM003`, ignoring comments and string literals).
- Declared `enum` kinds reject unknown `<Kind:Variant>` references (`ULM005`).

### Example Snippet

```text
<Domain:WebChatSystem>

[ClientEvent:RequestLogin] -> {
    ? .username != ""
    ? .password != ""
} => {
    ! <Service:Crypto>.HashPassword(.password) -> $hashed_password
    ! <IO:ClientEgress>.SendToServer([Payload:LoginRequest(User: .username, Pass: $hashed_password)])
}
```

### Compressed form

```text
(DOM:WCS)(EV:LPREQ)[?(UN)!=""&?(PW)!=""]=>{!(SRV:CRY).Hsh(PW)->$hp,!(IO:CEG).Snd([PL:LREQ(U:UN,P:$hp)])}
```

---

## Subset 2: UIO (Universal IO Markup)

**File extension:** `.uio`  
**Scope:** IO contracts — network packets, bus frames, GPIO signals, PCB traces, any channel crossing a boundary.  
**What it defines:** How components communicate.

### Operators (UIO Only)

| Operator | Name | Meaning | Example |
|----------|------|---------|---------|
| `#` | Comment | Ignored by compiler | `# WebSocket framing` |
| `<IO:Name>` | IO ontology | Root channel namespace | `<IO:WebChatPipe>` |
| `::` | Frame ID | Packet opcode, bus addr, signal code, wire marker | `::0x01`, `::GPIO_READY` |
| `@` | Directive | Channel type, transport, encoding, electrical constraints | `@Channel(type: network)`, `@WebSocket(path: /chat)` |
| `$Name` | Schema | Serialization or signal-field blueprint | `$LoginRequest { username: string, password: string }` |
| `[Junction:Name]` | Junction | Ingress/egress routing scope | `[Ingress: Stream]`, `[Egress: Stream]` |
| `->` | Route | Maps frame ID or payload to ULM event / egress | `::0x01 -> [ServerEvent:OnLoginPayloadReceived]` |
| `<` | Overload step | Cumulative arity extension after base `{ ... }` | `{ a: string } < { b: integer }` → two variants |

### Channel Types

UIO supports any physical/logical medium as a "channel":

| Type | Examples |
|------|----------|
| `network` | WebSocket, gRPC, HTTP, custom TCP |
| `bus` | I2C, SPI, UART, CAN |
| `signal` | GPIO, interrupt lines, PCB traces |
| `process` | IPC pipes, shared memory, message queues |
| `library` | Capability API catalog (`::op` + `$Schema`); ingress optional |
| `compile_time` | Module registry / semantic metadata |

### Structural Rules

1. **File opens with IO ontology:** `<IO:...>`
2. **Global directives establish defaults:** `@Channel(...)`, `@Charset(...)`, `@Transport(...)`
3. **Frame IDs are unique per namespace:** `::0x01`, `::0x02`, etc.
4. **Schemas link to ULM:** `$Schema` fields must match `[Payload:Schema(...)]` in ULM.
5. **Ingress routes (optional):** Map inbound frames to `[Event:...]` (library/process) or `[ServerEvent:...]` / `[ClientEvent:...]` (wire).
6. **Egress routes:** Map ULM `[Payload:...]` to outbound frames (wire).

### Lint Rules

- Every `::` frame ID has exactly one `$` schema (or explicit empty payload).
- Every ingress route targets a declared ULM event of the matching kind.
- Every egress route sources declared ULM `[Payload:...]` type.
- No UI roles, region trees, or ULM transition logic.

### Example Snippet

```text
<IO:WebChatPipe>

@Channel(type: network)
@Charset(encoding: UTF-8, normalization: NFC)
@WebSocket(path: /chat, multiplex: true)
@Transport(encoding: $JSON, security: TLS)

::0x01 $LoginRequest  { username: string, password: string }
::0x02 $LoginResponse { status: int32, token: string, reason: string }

[Ingress: Stream] -> {
    ::0x01 -> [ServerEvent:OnLoginPayloadReceived]
}

[Egress: Stream] -> {
    [Payload:LoginResponse] -> ::0x02
}
```

### Compressed form

```text
(IO:WCP)@Chn(net)@Chr(UTF-8,NFC)@WS(/chat)@Trn($JSON,TLS)::0x01$LRQ{un:str,pw:str}::0x02$LRS{st:i32,tk:str,rs:str}[Ing:Str]->{::0x01->EV:LPKTRC}[Egr:Str]->{PL:LRS->::0x02}
```

---

## Subset 3: UIM (Universal Interface Markup)

**File extension:** `.uim`  
**Scope:** Spatial topology, semantic roles, affordances, visibility.  
**What it defines:** Where things appear and what role they play.

A manifest may contain **multiple** `.uim` files — one per surface (sign-in, messenger hub, DM chat, group chat, etc.). Surfaces link via `!Link(target: <Surface:...>)`.

### Operators (UIM Only)

| Operator | Name | Meaning | Example |
|----------|------|---------|---------|
| `#` | Comment | Ignored by compiler | `# Header region` |
| `<Surface:Name>` | Surface | Root screen or panel ontology | `<Surface:WebChatLogin>` |
| `[Region:Name]` | Region | Named spatial subtree | `[Region:Form]` |
| `>` | Nest | Parent contains child | `> Stack(V, center, stretch)` |
| `\|` | Sibling | Ordered peer within same parent | `\| [Region:Form]` |
| `@` | Directive | Layout density, flow, breakpoint name | `@density(comfortable)` |
| `&name` | Slot | Named content / affordance anchor | `&username`, `&submit` |
| `$token` | Token ref | References `presentation.yaml` value | `$accent`, `$surface-primary` |
| `%Type(...)` | Presentation | Non-interactive visual primitive | `%Icon(brand, size: 2)`, `%Alert(danger)` |
| `?` | Visibility guard | Shows slot when ULM state matches | `? .auth_status == <ChatStatus:Success>` |
| `!` | Affordance | Interactive element bound to ULM ref | `!Field(bind: <Domain:WebChatSystem>.username)`, `!PrimaryAction(on: [ClientEvent:RequestLogin])` |
| `~` | Breakpoint patch | Opens delta-only override block | `@breakpoint(narrow) ~ { ... }` |

### Layout Primitives (Closed Set)

Every region declares exactly one layout primitive:

| Primitive | Purpose | Parameters |
|-----------|---------|------------|
| `Stack(axis, align, justify)` | Linear children along H or V | `axis`: H/V; `align`, `justify` |
| `Grid(cols, rows)` | Explicit grid | column count, row count |
| `Split(ratio)` | Two-pane divider | split position (0.0–1.0) |
| `Overlay(z)` | Layered regions (modal, toast, HUD) | z-order depth |
| `Scroll` | Overflow container | — |
| `Cluster` | Tight grouping (toolbar, button row) | alignment |
| `Rail` | Persistent side region | width/height proportions |
| `Canvas` | Free semantic zones (dashboard tiles) | — |

### Semantic Roles (Closed Set)

Roles resolve per-target at compile time. Use these instead of widget names:

| Category | Roles |
|----------|-------|
| **Chrome** | Header, Footer, Sidebar, StatusBar, Toolbar |
| **Content** | Body, Section, Card, List, Detail, Empty |
| **Input** | Field, Toggle, Selector, Slider |
| **Action** | PrimaryAction, SecondaryAction, DestructiveAction, Link |
| **Feedback** | Alert, Badge, Progress, Toast |
| **Media** | Avatar, Icon, Thumbnail, Chart |
| **Navigation** | NavItem, Breadcrumb, Tab, Step |

### Design Invariants

- **Topology only; no pixels.** Regions and proportions, never absolute coordinates.
- **Closed primitive set.** Finite, lintable primitives.
- **Semantic roles, not widgets.** `PrimaryAction` → button or link depending on platform.
- **Ordinal tokens, not aesthetics.** Use emphasis levels (`1`, `2`, `3`) and token refs (`$accent`), not raw CSS/hex.
- **Document order is canonical.** Sibling order = visual order = tab order.
- **Bind to ULM by reference.** UIM declares placement; ULM declares behavior.
- **Breakpoint patches are deltas only.** Unmentioned structure inherits from base tree.

### Structural Rules

1. **File opens with surface ontology:** `<Surface:Name>`
2. **Global directives set defaults:** `@density(...)`, `@flow(...)`
3. **Regions have exactly one layout primitive:** `[Region:Name] > Stack(...)`
4. **Slots are unique per surface:** `&slotName`
5. **Affordances bind to ULM:** `!PrimaryAction(on: [Event:...]` or `[ClientEvent:...]` for wire, `bind: <Domain:...>.field)`
6. **Visibility guards reference ULM state:** `? .field == <Enum:Value>`
7. **Breakpoint blocks contain only deltas:** Density, flow, proportion tweaks, no full redeclaration.

### Lint Rules

- Every `!` affordance binds to valid ULM event or state field.
- Every `?` guard references resolvable ULM state; no embedded logic.
- Every region has exactly one layout primitive.
- Every `&slot` ID is unique within its surface.
- Breakpoint blocks contain deltas only.
- No frame IDs, IO schemas, or service mutations.

### Example Snippet

```text
<Surface:WebChatLogin>

@density(comfortable)
@flow(reading: top-to-bottom, tab: document-order)

[Region:LoginShell] > Stack(V, center, stretch) {
    [Region:Brand] > Cluster(center) {
        &logo    %Icon(brand, size: 2)
        &title   %Text(heading, emphasis: 2) "Messenger"
    }
    |
    [Region:Form] > Stack(V, stretch) {
        &username  !Field(bind: <Domain:WebChatSystem>.username, label: "Username or email")
        &password  !Field(bind: <Domain:WebChatSystem>.password, mask: true, label: "Password")
        &submit    !PrimaryAction(on: [ClientEvent:RequestLogin]) "Sign In"
        &messenger !Link(target: <Surface:WebChatMessenger>) "Open messenger"
    }
    |
    [Region:Feedback] > Stack(V) {
        ? .auth_status == <ChatStatus:InvalidCredentials> => &error %Alert(danger) "Invalid credentials"
        ? .auth_status == <ChatStatus:Success>           => &ok     %Alert(success) "Signed in"
    }
}

@breakpoint(narrow) ~ {
    @density(compact)
}
```

### Compressed form

```text
(SRF:WCL)(RG:LS)>Stk(V,ctr,str){(RG:br)>Clst(ctr){&lg%Icn(br,2),&tl%Txt(hd,2)"Messenger"}|(RG:fm)>Stk(V,str){&un!Fld(bd:DOM:WCS.un),&pw!Fld(bd:DOM:WCS.pw,m:T),&sb!Pri(on:EV:LPREQ)"Sign In"}|(RG:fb)>Stk(V){?...}}~(bp:narrow){@dn(compact)}
```

---

## Support Manifests

### `presentation.yaml`

Maps semantic tokens to target-resolved values. Structure stays in `.uim`; skin is here.

```yaml
presentation_tokens:
  density:
    compact:     { spacing_unit: 4, type_scale: 0.9 }
    comfortable: { spacing_unit: 8, type_scale: 1.0 }
  
  emphasis:
    1: body
    2: heading
    3: display
  
  roles:
    PrimaryAction:     { fill: $accent, emphasis: 2 }
    Field:             { border: $surface-border, padding: $spacing-2 }
  
  surfaces:
    WebChatLogin:      { background: $surface-primary, max_width: "60%" }
    WebChatMessenger:  { background: $surface-primary, max_width: "60%" }
    WebChatDM:           { background: $surface-primary, max_width: "70%" }
```

### `environment.schema.yaml` (agnostic)

Declares `<Service:...>` slots and provider kinds. Packed into AIO; contains **no secrets**.

```yaml
infrastructure_bindings:
  - ontology: "<Service:Database>"
    provider_kind: postgres
    required: true

  - ontology: "<Service:Crypto>"
    provider_kind: argon2id
    required: true

  - ontology: "<Service:SessionManager>"
    provider_kind: jwt
    required: true
```

### `environment.sealed.yaml` (emit-time)

Concrete bindings with credentials. **Never** packed into AIO.

```yaml
infrastructure_bindings:
  - ontology: "<Service:Database>"
    provider: "PostgreSQL"
    connection_string: "postgres://chat-db.internal:5432/messenger"
    pool_size: 32

  - ontology: "<Service:Crypto>"
    library: "Argon2id"
    memory_cost_kb: 65536

  - ontology: "<Service:SessionManager>"
    mechanism: "JWT"
    secret_key: "env://WEB_CHAT_SESSION_SECRET_KEY"
    token_expiry: "7d"
```

### `target.yaml`

Declares client/server language, runtime, concurrency, and IO constraints.

```yaml
target_constraints:
  client_build:
    language: "TypeScript"
    framework: "React"
    environment: "Browser (SPA)"
    networking: "WebSocket over TLS"

  server_build:
    language: "Node"
    runtime: "Headless Linux Container"
    concurrency_model: "Async event loop"
    networking: "WebSocket over HTTP/1.1"
```

---

## Cross-Markup Anchoring

HDSS links subsets **by name reference**, not by shared operators:

| Link | Mechanism | Example |
|------|-----------|---------|
| **UIO → ULM** | Optional `[Ingress]` routes `::frame` to `[Event:...]` or wire events | `::0x01 -> [ServerEvent:OnLoginPayloadReceived]` (wire) |
| **ULM → UIO** | `[Payload:Type]` must match `$Type` schema | `[Payload:LoginRequest(...)]` ↔ `$LoginRequest { username: string, password: string }` |
| **UIM → ULM** | `!Affordance(on: [Event:...]` or `[ClientEvent:...])`, `bind: <Domain:...>.field` | `!PrimaryAction(on: [Event:LoadProfile])` (library) |
| **UIM → UIM** | `!Link(target: <Surface:...>)` | `!Link(target: <Surface:WebChatMessenger>)` |
| **UIM → presentation** | `$token` references in `.uim` resolve in `presentation.yaml` | `$accent`, `$surface-primary` |

The compiler verifies all anchors at synthesis time. Broken cross-refs fail the build.

---

## Tooling Workflow

Reference Python CLI at [tooling/](../tooling/). Install:

```bash
cd megaliths/hdss/tooling
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
```

### Recommended order

```bash
hdss lint <manifest>/              # parse + lint + cross-refs + ULM circuit analysis
hdss lint <manifest>/ --strict     # promote proven ULM circuit findings to errors
hdss pack <manifest>/ -o <basename>  # → <basename>.aio + <basename>.min.aio + <basename>.map
hdss verify <basename>.aio
hdss verify <basename>.min.aio --map <basename>.map
hdss unminify <basename>.min.aio --map <basename>.map  # restore source .aio
hdss unpack <basename>.aio --map <basename>.map -o <dir>/
hdss preview <manifest>/ --open  # render UIM surfaces with presentation tokens
```

`pack -o` takes a **basename prefix** (not a directory): `-o web_chat` writes `web_chat.aio`, `web_chat.min.aio`, and `web_chat.map`.

`hdss emit` is specified in [AIO.md](AIO.md) as **planned, contract-only, and not yet implemented**: it will emit `.uio` wire/protocol schemas (`.proto`, C headers, TS/Python/Go structs, opcode tables), `.ulm` typed event/handler stubs (no body codegen), and optional `.uim` route/slot manifests, leaving idiomatic implementation bodies to AI agents. Until emit lands, synthesis output is validated markup + preview HTML:

```bash
hdss emit <manifest>/ --target target.yaml --env environment.sealed.yaml
```

### Parser isolation

| Subset | Strategy | Module |
|--------|----------|--------|
| **UIO** | Lark PEG grammar | `tooling/hdss/parse/uio/` |
| **UIM** | Hand-rolled block parser | `tooling/hdss/parse/uim/` |
| **ULM** | Regex extraction + AST for circuit lint | `tooling/hdss/parse/ulm/` |

Grammars must not share operator tables.

---

## Diagnostic Codes

Structured diagnostics use stable codes. Exit code 1 on any `error`; warnings do not fail unless promoted by `--strict`.

### AIO (pack / verify)

| Code | Severity | Meaning |
|------|----------|---------|
| `AIO001` | error | Member digest mismatch |
| `AIO002` | error | Root digest mismatch |
| `AIO003` | error | Anchor unresolved |
| `AIO004` | error | Forbidden member in agnostic bundle (`target.yaml`, secrets) |
| `AIO005` | error | Missing required member |
| `AIO006` | error | Unknown `aio_version` |

### ULM

| Code | Severity | Meaning |
|------|----------|---------|
| `ULM000` | error | Parse error |
| `ULM001` | error | Missing root `<Domain:...>` |
| `ULM002` | warning | No events declared |
| `ULM003` | error | Forbidden UIO/UIM operator in ULM |
| `ULM010` | warning* | Unreachable statement after `exit` |
| `ULM011` | warning* | Unreachable branch |
| `ULM012` | warning* | Guard always false |
| `ULM013` | warning* | Guard always true (redundant) |
| `ULM014` | warning* | Dead fallback (`~`) |
| `ULM015` | warning | Opaque binding — mutation uses untested service result |

\*Promoted to `error` with `hdss lint --strict`.

### UIO

| Code | Severity | Meaning |
|------|----------|---------|
| `UIO000` | error | Parse error |
| `UIO001` | error | Missing root `<IO:...>` |
| `UIO002` | error | Duplicate frame ID |
| `UIO003` | error | Frame missing `$` schema |
| `UIO004` | error | Ingress route missing ULM event target |
| `UIO005` | error | Egress route must source `[Payload:...]` |
| `UIO008` | error | Frame ID ends with ambiguous `_<digits>` suffix |

### UIM

| Code | Severity | Meaning |
|------|----------|---------|
| `UIM000` | error | Parse error |
| `UIM001` | error | Missing root `<Surface:...>` |
| `UIM002` | error | Duplicate region name |
| `UIM003` | error | Region missing layout primitive |
| `UIM004` | error | Duplicate slot ID |
| `UIM005` | error | `PrimaryAction` missing `on:` event binding |
| `UIM006` | error | Breakpoint patch redeclares regions or slots (must be delta-only) |

### Cross-markup (`XREF`)

| Code | Severity | Meaning |
|------|----------|---------|
| `XREF001` | error | UIO ingress targets undeclared ULM event |
| `XREF002` | error | UIO egress sources undeclared ULM payload |
| `XREF003` | error | ULM `[Payload:...]` has no matching UIO `$` schema |
| `XREF004` | error | UIM affordance binds undeclared ULM event (`[Event:...]` or `[ClientEvent:...]`) |
| `XREF005` | error | UIM bind references undeclared `<Domain:...>` (any `logic/*.ulm`) |
| `XREF006` | error | UIM guard references undeclared ULM entity |
| `XREF007` | warning | ULM `<Service:...>` not in `environment.schema.yaml` |
| `XREF008` | error | ULM payload field not satisfiable by UIO schema |

Use `--format json` on `lint` and `verify` for machine-readable output.

---

## Synthesis Guidelines

### 1. Parse Per-Grammar

- When you see `.ulm`, invoke ULM lexer/parser.
- When you see `.uio`, invoke UIO lexer/parser.
- When you see `.uim`, invoke UIM lexer/parser.
- **Do not cross-apply operators.** `::` in ULM is not valid; `?` in UIO has different meaning than in ULM.

### 2. Validate Cross-Refs

For each symbol in a file:

- **ULM `<Service:Name>`** → must exist in `environment.schema.yaml` (and concrete values in `environment.sealed.yaml` at emit time).
- **ULM `[Payload:Type]`** → must have matching `$Type` in `.uio`.
- **UIO `[Ingress]` route `::frame`** (when present) → must route to declared `[Event:...]`, `[ClientEvent:...]`, or `[ServerEvent:...]` in ULM.
- **UIM `!Affordance(on: [Event:...]` or `[ClientEvent:...], bind: <Domain:...>.field)`** → event and domain must exist in merged ULM index.
- **UIM `!Link(target: <Surface:...>)`** → target surface must exist in another `.uim` file.
- **UIM `$token`** → must exist in `presentation.yaml`.

### 3. Formal Verification

Before emission, check:

- **ULM invariants:** Every mutation has a binding; every payload has a schema.
- **UIO invariants:** Every frame has a schema; every ingress/egress route is valid.
- **UIM invariants:** Every region has one primitive; every affordance binds; every guard references resolvable state.
- **Cross-markup invariants:** No dangling references; no circular dependencies.

### 4. Emit Platform Code

Using `target.yaml` constraints:

- Generate client code in specified language (TypeScript, Swift, Kotlin, etc.).
- Generate server code in specified language (Node, Go, Rust, Python, etc.).
- Implement WebSocket/gRPC/HTTP transport per channel directives in `.uio`.
- Resolve affordances to native controls per `presentation.yaml`.
- Inline all ontology bindings from `environment.sealed.yaml`.

### 5. Minified Transfer

`hdss pack` always emits a source `.aio` and a minified `.min.aio` (compact wire + `encoding: minified`); `.map` pairs with `.min.aio`. Segments do **not** merge — each subset minifies independently:

```
[UIM segment][ULM segment][UIO segment]
```

See [BYTECODE.md](BYTECODE.md).

---

## Validation Checklist

Before synthesis, verify:

- [ ] **ULM files:** Every `<Domain:...>` is declared; every `<Service:...>` is in `environment.schema.yaml`; every `[Payload:...]` has a UIO `$` schema.
- [ ] **UIO files:** Every `::` frame has a `$` schema; every `[Ingress]` route exists in ULM; every `[Egress]` route exists in ULM.
- [ ] **UIM files:** Every `[Region:...]` has one primitive; every `!` affordance binds to ULM; every `?` guard references ULM state; every `$token` exists in `presentation.yaml`; every `!Link` targets a declared surface.
- [ ] **Cross-refs:** No circular dependencies; all forward references resolved.
- [ ] **Target.yaml:** Client/server languages specified; concurrency models compatible with chosen runtimes.
- [ ] **Presentation.yaml:** All tokens referenced in UIM exist and resolve to valid platform values.
- [ ] **Environment.schema.yaml:** All service slots match ontologies in ULM.
- [ ] **Environment.sealed.yaml:** Credentials and endpoints valid (emit-time only).
- [ ] **Tooling:** `hdss lint` passes; `hdss verify` passes after pack (both `.aio` and `.min.aio`).

---

## Example: Web Chat

The canonical reference package is [examples/web-chat/](../examples/web-chat/) — an MSN-style messenger with sign-in, friend management, direct messages, and group chats. Annotated walkthrough: [examples/web-chat.md](../examples/web-chat.md).

### Files

| File | Purpose |
|------|---------|
| `logic/web_chat.ulm` | Login, add friend, send message, create group |
| `io/web_chat.uio` | WebSocket frame definitions; ingress/egress routes |
| `interface/web_chat.uim` | Sign-in surface |
| `interface/web_chat_messenger.uim` | Contacts hub |
| `interface/web_chat_dm.uim` | Direct message chat |
| `interface/web_chat_group_chat.uim` | Group chat |
| `interface/web_chat_add_friend.uim` | Add friend form |
| `interface/web_chat_group.uim` | Create group form |
| `presentation.yaml` | Button styles, form spacing, alert colors |
| `environment.schema.yaml` | Declares `<Service:Crypto>`, `<Service:Database>`, `<Service:SessionManager>` slots |
| `target.overlay.yaml.example` | Emit-time target (TypeScript/React client, Node server) |
| `environment.sealed.yaml.example` | Emit-time bindings (Argon2id, PostgreSQL, JWT) |
| `web_chat.aio` + `web_chat.min.aio` + `web_chat.map` | AIO conformance fixture |

### Cross-Markup Anchors

| Anchor | ULM | UIO | UIM |
|--------|-----|-----|-----|
| Sign in | `[ClientEvent:RequestLogin]` | `::0x01 $LoginRequest` | `WebChatLogin`: `&username`, `&password`, `&submit` |
| Login response | `[Payload:LoginResponse]` | `::0x02 $LoginResponse` | `WebChatLogin`: `&error`, `&ok` |
| Add friend | `[ClientEvent:RequestAddFriend]` | `::0x03 $AddFriendRequest` | `WebChatAddFriend`: `&friend_query`, `&submit` |
| Friend response | `[Payload:AddFriendResponse]` | `::0x04 $AddFriendResponse` | `&not_found`, `&added` |
| Send message | `[ClientEvent:RequestSendMessage]` | `::0x05 $SendMessageRequest` | `WebChatDM` / `WebChatGroupChat`: `&compose`, `&send` |
| Live message | `[Payload:ChatMessage]` | `::0x06 $ChatMessage` | `&message_log` on chat surfaces |
| Create group | `[ClientEvent:RequestCreateGroup]` | `::0x07 $CreateGroupRequest` | `WebChatNewGroup`: `&group_name`, `&submit` |
| Group response | `[Payload:CreateGroupResponse]` | `::0x08 $CreateGroupResponse` | `&created` |

### Tooling smoke test

```bash
cd megaliths/hdss/tooling && pip install -e ".[dev]"
hdss lint ../examples/web-chat/
hdss pack ../examples/web-chat/ -o ../examples/web-chat/web_chat
hdss verify ../examples/web-chat/web_chat.aio
hdss verify ../examples/web-chat/web_chat.min.aio --map ../examples/web-chat/web_chat.map
hdss preview ../examples/web-chat/ --open
```

---

## Key Takeaways

1. **Isolation by design.** Each subset has its own grammar, operators, and linter. No cross-contamination.
2. **Intent-driven.** Describe *what* your app does (ULM), *how it talks* (UIO), and *where things go* (UIM). Platform details are injected at emit time.
3. **Deterministic.** No heuristics or guesses. Formal verification ensures correctness before code generation.
4. **Reusable.** Same HDSS package compiles to TypeScript/Node, C++/Go, Rust/Python, Swift/Kotlin — without markup changes.
5. **Auditable.** Each generated line traces back to specific markup lines and bindings.

---

## Related Resources

- [HDSS.md](HDSS.md) — Paradigm overview and system architecture.
- [AIO.md](AIO.md) — Agnostic Intent Object bundle format (portable packages).
- [BYTECODE.md](BYTECODE.md) — Compressed form and minified wire.
- [ULM.md](ULM.md) — Complete specification and operator reference.
- [UIO.md](UIO.md) — Complete specification and channel model.
- [UIM.md](UIM.md) — Complete specification and layout primitives.
- [tooling/README.md](../tooling/README.md) — CLI install, commands, parser strategy.
- [examples/web-chat.md](../examples/web-chat.md) — Annotated walkthrough.
- [examples/web-chat/](../examples/web-chat/) — AIO conformance fixture (source files + `web_chat.aio` / `web_chat.min.aio` / `web_chat.map`).
