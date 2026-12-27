# Raw Natural-Language Specification: Spacecraft Orbital Thruster GNC

## Overview
Design the attitude guidance, navigation, and control (GNC) logic, radio link protocol, mission-control console, presentation tokens, and required subsystem service bindings for a spacecraft under the domain `OrbitalGnc`.

## External Service Bindings
Declare three required external bindings:
1. `AttitudeEstimator` (provider kind `star_tracker_kalman`): verifies star-tracker pointing lock from attitude error telemetry.
2. `ReactionWheels` (provider kind `brushless_momentum_wheel`): commands sun-pointing safe spin during attitude loss or emergency abort.
3. `ThrusterValve` (provider kind `cold_gas_solenoid`): fires timed cold-gas thruster pulses along a chosen body axis.

## Radio Link Protocol (`GncLink`)
Communication travels over a `signal` channel using CCSDS framing encrypted with AES-256-GCM (`aes256_gcm`). Define four frames:
- Frame `star_frame` with schema `StarTrackerFrame`: `craft_id` (string), `attitude_err_deg` (float), `sun_angle_deg` (float).
- Frame `att_telemetry` with schema `AttitudeTelemetry`: `craft_id` (string), `status` (string).
- Frame `deltav_burn` with schema `DeltaVBurnCmd`: `craft_id` (string), `axis` (string), `burn_ms` (32-bit integer).
- Frame `safe_mode` with schema `SafeModeCmd`: `craft_id` (string).

Routing:
- Inbound (`RadioDownlink`): `star_frame` dispatches to server event `OnStarTrackerFrame`.
- Outbound (`RadioUplink`): payload `AttitudeTelemetry` maps to `att_telemetry`, payload `DeltaVBurnCmd` maps to `deltav_burn`, and payload `SafeModeCmd` maps to `safe_mode`.

## Control Logic (`OrbitalGnc`)
1. **Star Tracker Frame (`OnStarTrackerFrame`, server event):**
   - Preconditions: `craft_id` non-empty and `attitude_err_deg` non-empty.
   - Call `AttitudeEstimator.CheckLock(craft_id, attitude_err_deg)` and store as `lock`.
   - If `lock.lost` is `true`, call `ReactionWheels.EnterSafeSpin(craft_id)`, downlink `AttitudeTelemetry` with `CraftId = craft_id` and `Status = GncStatus:SafeMode`, and exit.
   - Otherwise, downlink `AttitudeTelemetry` with `CraftId = craft_id` and `Status = GncStatus:Locked`.

2. **Execute Delta-V Burn (`ExecuteDeltaVBurn`, client event):**
   - Preconditions: `craft_id`, `burn_ms`, and `axis` must all be non-empty.
   - Call `ThrusterValve.FirePulse(craft_id, axis, burn_ms)` and uplink `DeltaVBurnCmd` with `CraftId = craft_id`, `Axis = axis`, and `BurnMs = burn_ms`.

3. **Command Safe Mode (`TriggerSafeMode`, client event):**
   - Precondition: `craft_id` must be non-empty.
   - Call `ReactionWheels.EnterSafeSpin(craft_id)` and uplink `SafeModeCmd` with `CraftId = craft_id`.

## Mission Control Surface (`GncMissionControl`)
Create surface `GncMissionControl` with compact density, top-to-bottom reading flow, and document-order tabbing.
- Root region `GncShell` (vertical stretched stack):
  1. `GncHeader` (centered cluster): brand icon (`brand`, size 2) and heading (`heading`, emphasis 2) "Orbital Thruster GNC".
  2. `BurnForm` (vertical stretched stack):
     - Input `craft_id` bound to `OrbitalGnc.craft_id`, label "Spacecraft ID".
     - Input `axis` bound to `OrbitalGnc.axis`, label "Thrust Axis (+X/-X/+Y/-Y/+Z/-Z)".
     - Input `burn_ms` bound to `OrbitalGnc.burn_ms`, label "Burn Duration (ms)".
     - Primary button `fire` triggering `ExecuteDeltaVBurn`, label "Execute Delta-V Burn".
     - Destructive button `safe` triggering `TriggerSafeMode`, label "Command Safe Mode".
  3. `GncStatusPanel` (vertical stack) guarded by `gnc_status`:
     - If `gnc_status == GncStatus:SafeMode`: danger alert `sm` "Safe mode — sun-pointing spin".
     - If `gnc_status == GncStatus:Locked`: success alert `lk` "Star tracker locked".

## Presentation Tokens
Density presets: `compact` (spacing unit 4, type scale 0.9) and `comfortable` (spacing unit 8, type scale 1.0). Roles: `PrimaryAction` (`$accent`, emphasis 2), `DestructiveAction` (`$danger`, emphasis 2), `Field` (border `$surface-border`, padding `$spacing-2`). Surface `GncMissionControl` uses `$surface-primary` background and `70%` max width.
