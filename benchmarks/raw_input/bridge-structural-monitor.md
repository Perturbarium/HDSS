# Raw Natural-Language Specification: Cable-Stayed Bridge Structural Health Monitor

## Overview
Design the control logic, fieldbus communication protocol, structural engineering operator console, visual tokens, and required external service bindings for a cable-stayed bridge structural health monitoring system under the domain `BridgeShm`.

## External Service Bindings
Declare three required, environment-specific services:
1. `ModalAnalyzer`, provider kind `fft_strain_processor`, used to evaluate structural load and wind resonance.
2. `DamperControl`, provider kind `tuned_mass_actuator`, used to engage and tune mass dampers.
3. `TrafficInterlock`, provider kind `plc_barrier_relay`, used to drop roadway traffic barriers and isolate affected spans.

## Fieldbus Communication Protocol (`BridgeBus`)
Messages travel over a `bus` channel using Modbus encoding with CRC-16 checksums (`crc16`). Define four framed messages:
- Frame `strain_sample` with schema `StrainSample`: `span_id` (string), `microstrain` (float), `wind_mps` (float).
- Frame `span_alert` with schema `SpanAlert`: `span_id` (string), `status` (string).
- Frame `lane_closure` with schema `LaneClosureCmd`: `span_id` (string), `reason` (string).
- Frame `damper_cmd` with schema `DamperCmd`: `span_id` (string), `damping_pct` (32-bit integer).

Routing on `FieldBus`:
- Inbound: `strain_sample` routes to server event `OnStrainSampleReceived`.
- Outbound: payload `SpanAlert` routes to frame `span_alert`, payload `LaneClosureCmd` routes to frame `lane_closure`, and payload `DamperCmd` routes to frame `damper_cmd`.

## Control Logic (`BridgeShm`)
1. **Incoming Strain Sample (`OnStrainSampleReceived`, server event):**
   - Preconditions: `span_id` must be non-empty and `microstrain` must be non-empty.
   - Call `ModalAnalyzer.EvaluateLoad(span_id, microstrain, wind_mps)` and capture the result as `struct`.
   - If `struct.exceeded` is `true`, engage tuned mass damping with `DamperControl.EngageTunedMass(span_id)`, close traffic with `TrafficInterlock.DropBarrier(span_id)`, emit `SpanAlert` over `BridgeEgress` with `SpanId = span_id` and `Status = BridgeStatus:CriticalLoad`, then exit.
   - Otherwise, emit `SpanAlert` over `BridgeEgress` with `SpanId = span_id` and `Status = BridgeStatus:Safe`.

2. **Manual Lane Closure (`RequestLaneClosure`, client event):**
   - Preconditions: `span_id` must be non-empty and `reason` must be non-empty.
   - Call `TrafficInterlock.DropBarrier(span_id)` and emit `LaneClosureCmd` over `BridgeEgress` with `SpanId = span_id` and `Reason = reason`.

3. **Engage Wind Damping (`EngageWindDamping`, client event):**
   - Preconditions: `span_id` must be non-empty and `damping_pct` must be non-empty.
   - Call `DamperControl.SetDampingRatio(span_id, damping_pct)` and emit `DamperCmd` over `BridgeEgress` with `SpanId = span_id` and `DampingPct = damping_pct`.

## Operator Console (`BridgeControlConsole`)
Create surface `BridgeControlConsole` with compact density, top-to-bottom reading flow, and document-order tabbing.
- Root region `BridgeShell` (vertical stretched stack):
  1. `BridgeHeader` (centered cluster): brand icon (`brand`, size 2) and heading (`heading`, emphasis 2) "Bridge Structural Monitor".
  2. `ClosureForm` (vertical stretched stack):
     - Input `span_id` bound to `BridgeShm.span_id`, label "Span ID (e.g. MAIN-WEST)".
     - Input `reason` bound to `BridgeShm.reason`, label "Closure Reason".
     - Destructive action button `close` triggering `RequestLaneClosure`, label "Close Span & Drop Barriers".
  3. `DamperForm` (vertical stretched stack):
     - Input `damping_pct` bound to `BridgeShm.damping_pct`, label "TMD Damping Ratio (%)".
     - Primary action button `engage` triggering `EngageWindDamping`, label "Engage Tuned Mass Damper".
  4. `BridgeStatusPanel` (vertical stack) guarded by `bridge_status`:
     - If `bridge_status == BridgeStatus:CriticalLoad`: danger alert `crit` "Critical resonance — barrier closed".
     - If `bridge_status == BridgeStatus:Safe`: success alert `safe` "Modal strain within design envelope".

## Presentation Tokens
Density presets: `compact` (spacing unit 4, type scale 0.9) and `comfortable` (spacing unit 8, type scale 1.0). Roles: `PrimaryAction` (`$accent`, emphasis 2), `DestructiveAction` (`$danger`, emphasis 2), `Field` (border `$surface-border`, padding `$spacing-2`). Surface `BridgeControlConsole` uses background `$surface-primary` and max width `70%`.
