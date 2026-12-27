# Raw Natural-Language Specification: Arena Audio & DMX Concert Rig Controller

## Overview
Design the live audio protection and DMX stage lighting control logic, show-network protocol, front-of-house (FOH) operator surface, presentation tokens, and required external service bindings under the domain `ConcertRig`.

## External Service Bindings
Declare two required external service bindings:
1. `DspLimiter` (provider kind `dante_dsp_matrix`): evaluates amplifier peak headroom and engages brickwall limiting when clipping is detected.
2. `DmxConsole` (provider kind `sacn_artnet_node`): recalls timed lighting cues and forces full emergency house lights on demand.

## Show Network Protocol (`RigNetwork`)
Messages travel over a `network` channel using OSC encoding on an isolated VLAN (`vlan_isolated`). Define four frames:
- Frame `amp_peak` with schema `AmpPeakTelemetry`: `rack_id` (string), `db_peak` (float), `temp_c` (float).
- Frame `rig_status` with schema `RigStatus`: `rack_id` (string), `status` (string).
- Frame `dmx_cue` with schema `DmxCueCmd`: `cue_number` (string), `fade_ms` (32-bit integer).
- Frame `house_lights` with schema `HouseLightsCmd`: `rack_id` (string).

Routing on `ShowNet`:
- Inbound: `amp_peak` dispatches to server event `OnAmpPeakTelemetry`.
- Outbound: `RigStatus` maps to `rig_status`, `DmxCueCmd` maps to `dmx_cue`, and `HouseLightsCmd` maps to `house_lights`.

## Control Logic (`ConcertRig`)
1. **Amplifier Peak Telemetry (`OnAmpPeakTelemetry`, server event):**
   - Preconditions: `rack_id` non-empty and `db_peak` non-empty.
   - Call `DspLimiter.CheckHeadroom(rack_id, db_peak)` and store as `amp`.
   - If `amp.clipping` is `true`, call `DspLimiter.EngageBrickwall(rack_id)`, emit `RigStatus` via `RigEgress` OSC with `RackId = rack_id` and `Status = RigState:LimiterTripped`, and exit.
   - Otherwise, emit `RigStatus` via `RigEgress` OSC with `RackId = rack_id` and `Status = RigState:ShowReady`.

2. **Fire Lighting Cue (`FireLightingCue`, client event):**
   - Preconditions: `cue_number` non-empty and `fade_ms` non-empty.
   - Call `DmxConsole.RecallCue(cue_number, fade_ms)` and emit `DmxCueCmd` via `RigEgress` OSC with `CueNumber = cue_number` and `FadeMs = fade_ms`.

3. **Emergency House Lights (`TriggerHouseLights`, client event):**
   - Precondition: `rack_id` non-empty.
   - Call `DmxConsole.ForceAllHouseFull()` and emit `HouseLightsCmd` via `RigEgress` OSC with `RackId = rack_id`.

## FOH Show Console (`FohShowConsole`)
Create surface `FohShowConsole` with compact density, top-to-bottom reading flow, and document-order tabbing.
- Root region `FohShell` (vertical stretched stack):
  1. `FohHeader` (centered cluster): brand icon (`brand`, size 2) and heading (`heading`, emphasis 2) "FOH Audio & Lighting Rig".
  2. `CuePanel` (vertical stretched stack):
     - Input `cue_number` bound to `ConcertRig.cue_number`, label "DMX Cue Number".
     - Input `fade_ms` bound to `ConcertRig.fade_ms`, label "Fade Time (ms)".
     - Primary button `fire` triggering `FireLightingCue`, label "Fire Lighting Cue".
  3. `SafetyPanel` (vertical stretched stack):
     - Input `rack_id` bound to `ConcertRig.rack_id`, label "Amp Rack ID".
     - Destructive button `house` triggering `TriggerHouseLights`, label "Emergency House Lights Full".
  4. `RigStatusPanel` (vertical stack) guarded by `rig_state`:
     - If `rig_state == RigState:LimiterTripped`: danger alert `lim` "DSP brickwall limiter engaged".
     - If `rig_state == RigState:ShowReady`: success alert `ok` "Racks nominal — show ready".

## Presentation Tokens
Density presets: `compact` (spacing unit 4, type scale 0.9) and `comfortable` (spacing unit 8, type scale 1.0). Roles: `PrimaryAction` (`$accent`, emphasis 2), `DestructiveAction` (`$danger`, emphasis 2), `Field` (border `$surface-border`, padding `$spacing-2`). Surface `FohShowConsole` uses `$surface-primary` background and `70%` max width.
