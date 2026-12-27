# Raw Natural-Language Specification: Precision Greenhouse Automation

## Overview
Design the closed-loop climate and fertigation control logic, fieldbus protocol, grower operations console, presentation tokens, and required external service bindings for a controlled-environment greenhouse under the domain `GreenhouseCtrl`.

## External Service Bindings
Declare four required external service bindings:
1. `ClimateEngine` (provider kind `vpd_pid_controller`): evaluates vapor pressure deficit (VPD) and CO2 readings to determine whether misting is required.
2. `FoggerRelay` (provider kind `ssr_solenoid_bank`): activates high-pressure misting nozzles for a greenhouse zone.
3. `NutrientDoser` (provider kind `peristaltic_ec_pump`): injects nutrient mix to hit a target electrical conductivity (EC).
4. `ShadeActuator` (provider kind `geared_curtain_motor`): deploys blackout shade curtains over a zone.

## Fieldbus Protocol (`GreenhouseBus`)
Messages travel over a `bus` channel encoded with CBOR and encrypted with AES-128 (`aes128`). Define four frames:
- Frame `zone_sensor` with schema `ZoneSensorReport`: `zone_id` (string), `vpd_kpa` (float), `co2_ppm` (32-bit integer).
- Frame `climate_stat` with schema `ClimateState`: `zone_id` (string), `status` (string).
- Frame `fertigation` with schema `FertigationCmd`: `zone_id` (string), `ec_target` (float).
- Frame `shade_cmd` with schema `ShadeCmd`: `zone_id` (string).

Routing on `SensorBus`:
- Inbound: `zone_sensor` routes to server event `OnZoneSensorReport`.
- Outbound: `ClimateState` maps to `climate_stat`, `FertigationCmd` maps to `fertigation`, and `ShadeCmd` maps to `shade_cmd`.

## Control Logic (`GreenhouseCtrl`)
1. **Zone Sensor Report (`OnZoneSensorReport`, server event):**
   - Preconditions: `zone_id` non-empty and `vpd_kpa` non-empty.
   - Call `ClimateEngine.EvaluateVpd(zone_id, vpd_kpa, co2_ppm)` and save as `climate`.
   - If `climate.too_dry` is `true`, call `FoggerRelay.MistZone(zone_id)`, send `ClimateState` over `GreenhouseEgress` with `ZoneId = zone_id` and `Status = GrowStatus:Misting`, and exit.
   - Otherwise, send `ClimateState` over `GreenhouseEgress` with `ZoneId = zone_id` and `Status = GrowStatus:Optimal`.

2. **Fertigation Pulse (`RunFertigationPulse`, client event):**
   - Preconditions: `zone_id` non-empty and `ec_target` non-empty.
   - Call `NutrientDoser.InjectMix(zone_id, ec_target)` and send `FertigationCmd` over `GreenhouseEgress` with `ZoneId = zone_id` and `EcTarget = ec_target`.

3. **Close Blackout Shade (`CloseBlackoutShade`, client event):**
   - Precondition: `zone_id` non-empty.
   - Call `ShadeActuator.Deploy(zone_id)` and send `ShadeCmd` over `GreenhouseEgress` with `ZoneId = zone_id`.

## Grower Console (`GreenhouseConsole`)
Create surface `GreenhouseConsole` with comfortable density, top-to-bottom reading flow, and document-order tabbing.
- Root region `GrowShell` (vertical stretched stack):
  1. `GrowHeader` (centered cluster): brand icon (`brand`, size 2) and heading (`heading`, emphasis 2) "Precision Greenhouse".
  2. `DosingForm` (vertical stretched stack):
     - Input `zone_id` bound to `GreenhouseCtrl.zone_id`, label "Zone ID (e.g. BAY-03)".
     - Input `ec_target` bound to `GreenhouseCtrl.ec_target`, label "Target EC (mS/cm)".
     - Primary button `dose` triggering `RunFertigationPulse`, label "Run Fertigation Pulse".
     - Destructive button `shade` triggering `CloseBlackoutShade`, label "Deploy Blackout Shade".
  3. `GrowStatusPanel` (vertical stack) guarded by `grow_status`:
     - If `grow_status == GrowStatus:Misting`: info alert `mist` "High-pressure fogger active".
     - If `grow_status == GrowStatus:Optimal`: success alert `opt` "VPD and CO2 in target band".

## Presentation Tokens
Density presets: `compact` (spacing unit 4, type scale 0.9) and `comfortable` (spacing unit 8, type scale 1.0). Roles: `PrimaryAction` (`$accent`, emphasis 2), `DestructiveAction` (`$danger`, emphasis 2), `Field` (border `$surface-border`, padding `$spacing-2`). Surface `GreenhouseConsole` uses `$surface-primary` background and `70%` max width.
