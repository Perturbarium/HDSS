# Raw Natural-Language Specification: Smart ICU Infusion Pump Controller

## Overview
Design the safety control logic, serial telemetry protocol, clinical bedside interface, presentation tokens, and required external service bindings for a smart ICU infusion pump under the domain `InfusionPump`.

## External Service Bindings
Declare four required external service bindings:
1. `OcclusionDetector` (provider kind `piezoresistive_pressure`): detects downstream or upstream line blockages from line pressure readings.
2. `MotorValve` (provider kind `stepper_peristaltic`): starts, controls, and halts the peristaltic pump motor and valve.
3. `NurseCall` (provider kind `hl7_alarm_gateway`): dispatches urgent clinical alarms to the nursing station.
4. `DrugLibrary` (provider kind `hospital_formulary_db`): checks ordered infusion rates against hospital dose-limit guardrails.

## Telemetry Protocol (`PumpLink`)
Messages use a `serial` channel carrying HL7-encoded frames secured with mutual TLS (`mTLS`). Define four framed messages:
- Frame `flow_tick` with schema `FlowSensorTick`: `patient_id` (string), `pressure_kpa` (float), `flow_ml_hr` (float).
- Frame `pump_alarm` with schema `PumpAlarm`: `patient_id` (string), `status` (string).
- Frame `start_infusion` with schema `StartInfusionCmd`: `patient_id` (string), `dose_ml_hr` (float), `clinician_pin` (string).
- Frame `stop_pump` with schema `StopPumpCmd`: `patient_id` (string).

Routing on `PumpSerial`:
- Inbound: `flow_tick` dispatches to server event `OnFlowSensorTick`.
- Outbound: payload `PumpAlarm` maps to frame `pump_alarm`, payload `StartInfusionCmd` maps to frame `start_infusion`, and payload `StopPumpCmd` maps to frame `stop_pump`.

## Safety Control Logic (`InfusionPump`)
1. **Flow Sensor Tick (`OnFlowSensorTick`, server event):**
   - Preconditions: `patient_id` non-empty and `pressure_kpa` non-empty.
   - Call `OcclusionDetector.CheckLine(patient_id, pressure_kpa)` and save as `line`.
   - If `line.occluded` is `true`, call `MotorValve.HaltInfusion(patient_id)`, call `NurseCall.RaiseAlarm(patient_id, "occlusion")`, emit `PumpAlarm` over `PumpEgress` with `PatientId = patient_id` and `Status = PumpStatus:Occluded`, then exit immediately.
   - Otherwise, emit `PumpAlarm` over `PumpEgress` with `PatientId = patient_id` and `Status = PumpStatus:Infusing`.

2. **Start Infusion (`ConfirmInfusionStart`, client event):**
   - Preconditions: `patient_id`, `dose_ml_hr`, and `clinician_pin` must all be non-empty.
   - Call `DrugLibrary.VerifyLimits(dose_ml_hr)`, then `MotorValve.StartRate(patient_id, dose_ml_hr)`, then send `StartInfusionCmd` over `PumpEgress` with `PatientId = patient_id`, `DoseMlHr = dose_ml_hr`, and `ClinicianPin = clinician_pin`.

3. **Emergency Stop (`EmergencyStopPump`, client event):**
   - Precondition: `patient_id` must be non-empty.
   - Call `MotorValve.HaltInfusion(patient_id)` and send `StopPumpCmd` over `PumpEgress` with `PatientId = patient_id`.

## Bedside Interface (`InfusionBedside`)
Create surface `InfusionBedside` with comfortable density, top-to-bottom reading flow, and document-order tabbing.
- Root region `PumpShell` (vertical stretched stack):
  1. `PumpHeader` (centered cluster): brand icon (`brand`, size 2) and heading (`heading`, emphasis 2) "Smart Infusion Pump".
  2. `OrderForm` (vertical stretched stack):
     - Input `patient_id` bound to `InfusionPump.patient_id`, label "Patient ID".
     - Input `dose_ml_hr` bound to `InfusionPump.dose_ml_hr`, label "Dose Rate (mL/hr)".
     - Masked password input `clinician_pin` bound to `InfusionPump.clinician_pin`, label "Clinician PIN".
     - Primary button `start` triggering `ConfirmInfusionStart`, label "Verify & Start Infusion".
     - Destructive button `stop` triggering `EmergencyStopPump`, label "Emergency Stop".
  3. `PumpStatusPanel` (vertical stack) guarded by `pump_status`:
     - If `pump_status == PumpStatus:Occluded`: danger alert `occ` reading "Line occlusion — infusion halted".
     - If `pump_status == PumpStatus:Infusing`: success alert `inf` reading "Infusing within drug-library limits".

## Presentation Tokens
Density presets: `compact` (spacing unit 4, type scale 0.9) and `comfortable` (spacing unit 8, type scale 1.0). Roles: `PrimaryAction` (`$accent`, emphasis 2), `DestructiveAction` (`$danger`, emphasis 2), `Field` (border `$surface-border`, padding `$spacing-2`). Surface `InfusionBedside` uses `$surface-primary` background and `65%` max width.
