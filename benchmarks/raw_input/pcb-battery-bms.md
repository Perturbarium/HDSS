# Raw Natural-Language Specification: Battery Management System (BMS) PCB

## Overview
Design the control logic, PCB bus communication protocol, operator bench interface, visual styling tokens, and external hardware service bindings for a battery management system (BMS) PCB under the domain name `BatteryBms`.

## Hardware and External Service Bindings
The system relies on three required, environment-specific hardware service bindings:
1. `ThermalGuard`, implemented by an NTC ADC monitor (`ntc_adc_monitor`), used to evaluate pack temperature and minimum cell voltage against safe operating limits.
2. `MosfetDriver`, implemented by a high-side contactor (`high_side_contactor`), used to disconnect the battery pack by opening the main contactor.
3. `CellBalancer`, implemented by a passive bleed resistor array (`passive_bleed_array`), used to bleed excess charge from higher-voltage cells during balancing cycles.

## PCB Bus Communication Protocol (`BmsBus`)
All messages travel over a PCB communication channel using CAN encoding protected by CRC-16 checksums (`crc16`). Define four framed messages:
- Frame `cell_telemetry` with schema `CellTelemetry`: contains `pack_id` (string), `max_temp_c` (32-bit integer), `min_cell_mv` (32-bit integer), and `pack_current_ma` (32-bit integer).
- Frame `bms_fault` with schema `BmsFaultFrame`: contains `pack_id` (string), `status` (string), and `temp_c` (32-bit integer).
- Frame `manual_cutoff` with schema `ManualCutoffCmd`: contains `pack_id` (string) and `operator_code` (string).
- Frame `balance_cmd` with schema `BalanceCmd`: contains `pack_id` (string) and `target_mv` (32-bit integer).

Routing on the `CanBus` channel:
- Inbound: frame `cell_telemetry` dispatches to the server event handler `OnCellTelemetryReceived`.
- Outbound: payload `BmsFaultFrame` serializes to frame `bms_fault`, payload `ManualCutoffCmd` serializes to frame `manual_cutoff`, and payload `BalanceCmd` serializes to frame `balance_cmd`.

## Control Logic and Safety Rules (`BatteryBms`)
1. **Incoming Cell Telemetry (`OnCellTelemetryReceived`, server event):**
   - Preconditions: `pack_id` must be non-empty and `max_temp_c` must be non-empty.
   - Call `ThermalGuard.CheckLimits(pack_id, max_temp_c, min_cell_mv)` and store the result as `safety`.
   - If `safety.overtemp` is `true`, immediately call `MosfetDriver.OpenMainContactor(pack_id)`, send `BmsFaultFrame` over `BmsEgress` CAN with `PackId = pack_id`, `Status = BmsStatus:ThermalCutoff`, and `TempC = max_temp_c`, then exit immediately.
   - Else if `safety.imbalanced` is `true`, call `CellBalancer.EnableBleed(pack_id, min_cell_mv)`, send `BmsFaultFrame` over `BmsEgress` CAN with `PackId = pack_id`, `Status = BmsStatus:Balancing`, and `TempC = max_temp_c`, then exit immediately.
   - Otherwise, send `BmsFaultFrame` over `BmsEgress` CAN with `PackId = pack_id`, `Status = BmsStatus:Nominal`, and `TempC = max_temp_c`.

2. **Manual Contactor Cutoff (`RequestManualCutoff`, client event):**
   - Preconditions: `pack_id` must be non-empty and `operator_code` must be non-empty.
   - Call `MosfetDriver.OpenMainContactor(pack_id)` and send `ManualCutoffCmd` over `BmsEgress` CAN with `PackId = pack_id` and `OperatorCode = operator_code`.

3. **Start Passive Cell Balancing (`StartCellBalance`, client event):**
   - Preconditions: `pack_id` must be non-empty and `target_mv` must be non-empty.
   - Call `CellBalancer.StartCycle(pack_id, target_mv)` and send `BalanceCmd` over `BmsEgress` CAN with `PackId = pack_id` and `TargetMv = target_mv`.

## Operator Bench Interface (`BmsBenchConsole`)
Create a single surface named `BmsBenchConsole` configured with compact density and top-to-bottom reading order with document-order tabbing.
- Root region `BmsShell`: vertical stretched stack containing four sub-regions separated by dividers:
  1. `BmsHeader` (centered cluster): a brand icon (`brand`, size 2) and a heading text (`heading`, emphasis 2) displaying "BMS PCB Bench Console".
  2. `CutoffPanel` (vertical stretched stack):
     - Input field `pack_id` bound to `BatteryBms.pack_id`, labeled "Pack ID (e.g. PACK-01)".
     - Masked password input field `operator_code` bound to `BatteryBms.operator_code`, labeled "Operator PIN".
     - Destructive action button `cutoff` triggering `RequestManualCutoff`, labeled "Open Main Contactor".
  3. `BalancePanel` (vertical stretched stack):
     - Input field `target_mv` bound to `BatteryBms.target_mv`, labeled "Target Cell Voltage (mV)".
     - Primary action button `balance` triggering `StartCellBalance`, labeled "Start Passive Balancing".
  4. `BmsStatusPanel` (vertical stack) with three mutually exclusive conditional alerts driven by `bms_status`:
     - When `bms_status` equals `BmsStatus:ThermalCutoff`: show danger alert `cut` reading "Thermal cutoff — contactor open".
     - When `bms_status` equals `BmsStatus:Balancing`: show warning alert `bal` reading "Cell bleed resistors active".
     - When `bms_status` equals `BmsStatus:Nominal`: show success alert `nom` reading "Pack voltage & temp nominal".

## Presentation Tokens
Define two density presets: `compact` (spacing unit 4, type scale 0.9) and `comfortable` (spacing unit 8, type scale 1.0). Style roles: `PrimaryAction` uses `$accent` fill at emphasis 2; `DestructiveAction` uses `$danger` fill at emphasis 2; `Field` uses `$surface-border` border and `$spacing-2` padding. Configure surface `BmsBenchConsole` with `$surface-primary` background and `70%` maximum width.
