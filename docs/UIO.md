# Universal IO Markup (UIO)

**Parent:** [HDSS](HDSS.md)  
**Extension:** `.uio`  
**Scope:** IO contracts between components — network packets, bus frames, GPIO signals, PCB trace routing, and any channel where data crosses a boundary. Not logic (ULM) or layout (UIM).

---

## 1. Abstract

**UIO** — **U**niversal **IO** **M**arkup. The HDSS subset for how components talk: framing, schemas, channel directives, and ingress/egress routes. Scope is not limited to IP networks — the same grammar describes gRPC streams, I2C/SPI/UART buses, GPIO handshakes, and netlist-level signal paths on a circuit board. Syntax is symbol-heavy and lintable **within UIO only**.

---

## 2. Channel Model

UIO treats every boundary as a **channel**. Channel type is declared via `@Channel(...)`; framing and routing use the same operators regardless of physical medium.

| Channel type | Examples |
|--------------|----------|
| `network` | gRPC, HTTP, WebSocket, custom TCP |
| `bus` | I2C, SPI, UART, CAN |
| `signal` | GPIO, interrupt lines, PCB traces between ICs |
| `process` | IPC pipes, shared memory, message queues |
| `library` | Callable capability surface (API catalog); no wire framing required |
| `compile_time` | Module registry, semantic IDs (build/metadata only) |

Root ontology: `<IO:Name>`. Specialized namespaces (`<Bus:...>`, `<Board:...>`) are permitted when they clarify the domain; they still parse under UIO rules.

**Library channels:** declare `::operation_id` + `$Payload` schemas. `[Ingress:...]` is optional; when present, routes may target `[Event:...]` in ULM (preferred) or wire kinds only if the library embeds a real client/server boundary.

---

## 3. Operator Lexicon

| Operator | Name | Meaning |
|----------|------|---------|
| `#` | Comment | Ignored by compiler |
| `<IO:Name>` | IO ontology | Root channel namespace |
| `::` | Frame ID | Packet opcode, bus address, signal code, or wire block marker |
| `@` | Directive | Channel type, transport, encoding, electrical/physical constraints |
| `$Name` | Schema | Serialization or signal-field blueprint |
| `[Junction:Name]` | Junction | Ingress/egress routing scope |
| `->` | Route | Maps frame ID or payload to ULM event / egress |

**Not valid in UIO:** ULM mutation (`!`), UIM layout (`>`, `|`, `&`), affordance bindings.

---

## 4. Structural Rules

1. Every file opens with `<IO:...>` (or a documented specialized IO namespace).
2. `@Channel(type: ...)` declares the physical/logical medium.
3. Global directives (`@Charset`, `@Transport`, `@Voltage`, `@Baud`, …) apply unless overridden on a schema.
4. Frame IDs are unique per IO namespace: `::0x01`, `::GPIO_READY`, `::I2C_ADDR_0x48`, …
5. `$Schema` field names must match `[Payload:Schema(...)]` usage in ULM.
6. **Cumulative overloads:** append parameters with `< { ... }` after the base `{ ... }`. Each step adds fields to every prior variant (arity ladder). Use a separate `::frame_id` when overloads branch (e.g. coordinates vs point).
7. `[Ingress:...]` is **optional**. When used, inbound frames map to ULM `[Event:...]` (library/process) or `[ServerEvent:...]` / `[ClientEvent:...]` (wire only).
8. `[Egress:...]` maps ULM `[Payload:...]` to outbound frames (wire channels).

---

## 5. Lint Rules

- Every `::` frame ID has exactly one `$` schema (or explicit empty payload).
- Every ingress route targets a declared ULM event of the matching kind (`[Event:...]`, `[ServerEvent:...]`, or `[ClientEvent:...]`).
- Overload steps must not redeclare an existing field name (`UIO006`); empty `< { }` steps warn (`UIO007`).
- Frame IDs must not end with `_` + digits only (`UIO008`); use semantic names or cumulative `<` overloads.
- In `--strict` mode, any `::frame_id` not referenced by `[Ingress:...]` or `[Egress:...]` emits an unused-frame warning (`UIO009`), unless the file declares `@Channel(type: library)`.
- Every egress route sources a declared ULM `[Payload:...]` type.
- Channel directives must be explicit when encoding or electrical constraints are non-default.
- No UI roles, region trees, or ULM transition logic in UIO source.

---

## 6. Example (`game_auth.uio`)

Network channel; same grammar applies to bus or board-level IO.

```text
# Universal IO Markup for Game Authentication
<IO:GameAuthPipe>

@Channel(type: network)
@Charset(encoding: UTF-8, normalization: NFC)
@gRPC(port: 50051, multiplex: true)
@Transport(encoding: $Protobuf, security: TLS)

::0x01 $LoginRequest  { username: string, password: string }
::0x02 $LoginResponse { status: int32, token: string, reason: string }

::0x03 $LegacyTelemetry {
    @Charset(encoding: ASCII)
    device_signature: string
}

[Ingress: Stream] -> {
    ::0x01 -> [ServerEvent:OnLoginPayloadReceived]
}

[Egress: Stream] -> {
    [Payload:LoginResponse] -> ::0x02
}
```

---

## 7. Compressed form (UIO segment)

```text
(IO:GAP)@Chn(net)@Chr(UTF-8,NFC)@gRPC(50051)@Trn($PB,TLS)::0x01$LRQ{un:str,pw:str}::0x02$LRS{st:i32,tk:str,rs:str}[Ing:Str]->{::0x01->EV:LPKTRC}[Egr:Str]->{PL:LRS->::0x02}
```

See [game-auth example](../examples/game-auth.md) for full cross-markup package.

---

## 8. Example (`capability_catalog.uio`) — library channel

No ingress; operations are the contract. ULM uses `[Event:...]` (see [library-package.md](../examples/library-package.md)).

```text
<IO:UtilitiesCatalog>

@Channel(type: library)

::chronicle_emit $ChronicleEmit { message: string, level: integer }
::loom_enqueue $LoomEnqueue { task_id: string, payload: string }
::create_hit $CreateHit { message: string, result: string }
    < { color: string }
    < { x: integer, y: integer }
```
