# Universal Logic Markup (ULM)

**Parent:** [HDSS](HDSS.md)  
**Extension:** `.ulm`  
**Scope:** State, events, conditions, mutations, transitions. Not IO contracts (UIO) or layout (UIM).

---

## 1. Abstract

**ULM** — **U**niversal **L**ogic **M**arkup. The HDSS subset for application behavior: state, events, conditions, mutations, and transitions. ULM expresses logic through explicit ontologies, scoped payloads, and transition boundaries. Mutable keywords are avoided; structure is carried by operators with fixed meaning **within ULM only**.

---

## 2. Operator Lexicon

| Operator | Name | Meaning |
|----------|------|---------|
| `#` | Comment | Ignored by compiler |
| `<Domain:Name>` / `<Entity:Name>` | Ontology | Binds token to domain model or global type |
| `[Scope:Name]` | Scope | Event, payload, or localized data block |
| `?` | Query | Lookup, condition check, data request |
| `!` | Mutation | Side effect, service call, state change |
| `->` | Pipe | Pass evaluated value to downstream context |
| `=>` | Transition | Event condition boundary → consequence block |
| `~` | Fallback | Failure / else path for evaluated operation |
| `$name` | Binding | Local result of upstream evaluation |

**Not valid in ULM:** UIO frame IDs (`::`), UIM layout operators (`>`, `|`, `&`), presentation tokens.

### Event kinds

| Scope | Use when |
|-------|----------|
| `[Event:Name]` | Domain or library behavior; integrator/UI actions that are not wire client roles |
| `[ClientEvent:Name]` | Client side of a **wire** package (browser/app initiator) |
| `[ServerEvent:Name]` | Server side of a **wire** package (inbound frame handler) |

Do not use `[ServerEvent:...]` / `[ClientEvent:...]` in a library-only package unless you are modeling an actual networked client and server.

---

## 3. Structural Rules

1. Every file opens with a root `<Domain:...>` or links to one via imports.
2. Optional top-level `const { NAME = value }` (or `const NAME = value`) and `enum Kind { Variant1, Variant2 }` blocks declare domain constants and enum registries directly inside the contract.
3. Events are `[Event:Name]` scopes for domain/library logic. Use `[ServerEvent:...]` / `[ClientEvent:...]` only when the package models a client/server wire boundary; ingress from UIO routes into the matching kind by reference.
4. Conditions use `?` (one predicate per line; `&&`/`||` are rejected by `ULM004`); branches support `==`, `!=`, `<`, `<=`, `>`, `>=` on `.field` and `$binding.field` refs; early exit uses `exit`; fallback `~ { ... }` may attach to a branch block or to an event handler body (`=> { ... } ~ { ... }`).
5. Service calls use ontology refs: `!<Service:Name>.Method(...)`.
6. Payload constructors use `[Payload:Type(...)]` and must match UIO `$` schemas by name.

---

## 4. Lint Rules

- Every `!` mutation targets a declared ontology or service binding.
- Every `[Payload:...]` field set must be satisfiable by a matching UIO `$` schema.
- Every `~` fallback must pair with a preceding conditional branch or event handler body.
- No spatial, typographic, or frame-ID vocabulary in ULM source (`ULM003`, ignoring comments and string literals).
- Compound logical operators (`&&`, `||`) are rejected with `ULM004`; split guards onto separate `?` lines or nest branch blocks.
- References to `<EnumKind:Variant>` where `EnumKind` is declared via `enum` must match a declared variant (`ULM005`).

### Logic circuit (`hdss lint`)

Contract-aware path analysis over ULM AST (inferred binding shapes, no external schema):

| Code | Default | `--strict` | Meaning |
|------|---------|------------|---------|
| ULM010 | warning | error | Unreachable statement after `exit` |
| ULM011 | warning | error | Unreachable branch (contradicts path facts) |
| ULM012 | warning | error | Always-false guard on entry path |
| ULM013 | warning | error | Always-true / redundant guard |
| ULM014 | warning | error | Dead `~` fallback arm |
| ULM015 | warning | warning | Query binding `$name` lacks field tests (partial analysis) |

Cross-file: programs sharing `<Domain:…>` merge inferred binding field usage.

---

## 5. Example (`game_auth.ulm`)

```text
# Game Authentication Core Handshake Logic
<Domain:GameAuthSystem>

[ClientEvent:RequestLogin] -> {
    ? .username != ""
    ? .password != ""
} => {
    ! <Service:Crypto>.HashPassword(.password) -> $hashed_password
    ! <IO:ClientEgress>.SendToServer([Payload:LoginRequest(User: .username, Pass: $hashed_password)])
}

[ServerEvent:OnLoginPayloadReceived] -> {
    ? .packet_type == <IO:Frame.LoginRequest>
} => {
    ? <Service:Database>.QueryAccount(.payload.username) -> $account_record

    $account_record.exists == false {
        ! <IO:ServerEgress>.SendToClient(.client_id, [Payload:LoginResponse(Status: <AuthStatus:InvalidCredentials>)])
        exit
    }

    $account_record.is_banned == true {
        ! <IO:ServerEgress>.SendToClient(.client_id, [Payload:LoginResponse(Status: <AuthStatus:Banned>, Reason: $account_record.ban_reason)])
        exit
    }

    $account_record.password_hash == .payload.password {
        ! <Service:SessionManager>.GenerateToken(.payload.username) -> $session_token
        ! <Service:Database>.UpdateLastLogin(.payload.username)
        ! <IO:ServerEgress>.SendToClient(.client_id, [Payload:LoginResponse(Status: <AuthStatus:Success>, Token: $session_token)])
    } ~ {
        ! <IO:ServerEgress>.SendToClient(.client_id, [Payload:LoginResponse(Status: <AuthStatus:InvalidCredentials>)])
    }
}
```

---

## 6. Compressed form (ULM segment)

```text
(DOM:GA)(EV:LPREQ)[?(UN)!=""&?(PW)!=""]=>{!(SRV:CRY).Hsh(PW)->$hp,!(IO:CEG).Snd([PL:LREQ(U:UN,P:$hp)])}|(EV:LPKTRC)[?(PKT)==<IO:F.LREQ>]=>{?(SRV:DB).Qry(.p.un)->$ar,...}
```

See [game-auth example](../examples/game-auth.md) for wire cross-markup.

---

## 7. Example (`runtime.ulm`) — library / integrator

```text
<Domain:MyRuntime>

[Event:LoadProfile] -> {
    ? .profile != ""
} => {
    ! <Domain:MyRuntime>.LoadModules(.profile)
    ! <Domain:MyRuntime>.BindServices()
}
```

UIM: `!PrimaryAction(on: [Event:LoadProfile])` — not `[ClientEvent:...]` unless a real wire client exists.

See [library-package.md](../examples/library-package.md).
