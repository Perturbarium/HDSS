# Smart ICU Infusion Pump Safety Controller Specification

## Purpose
Describe the control software, telemetry connection, bedside touchscreen, and hardware dependencies for a smart hospital intravenous infusion pump. It watches line pressure for blockages, immediately halts flow and alerts nurses if a line is blocked, checks ordered doses against the hospital drug library before starting, and requires a clinician PIN to begin an infusion.

## External Subsystems
Four physical or hospital subsystems must be wired in:
- A pressure-based blockage detector using a piezoresistive sensor on the tubing.
- A stepper-driven peristaltic pump motor and valve that starts or stops fluid delivery.
- A nurse-call alarm gateway using hospital messaging standards so urgent alerts reach the desk.
- A hospital drug-library database containing safe minimum and maximum dose rates.

## Telemetry Link
The pump talks over a serial connection using HL7 healthcare messages protected by mutual TLS encryption.

Four messages are defined:
1. **Flow sensor reading** arriving from the pump: patient identifier (text), tubing pressure in kilopascals (decimal number), and measured flow rate in milliliters per hour (decimal number).
2. **Pump alarm update** sent out: patient identifier (text) and pump status (text, either occluded or infusing).
3. **Start infusion command** sent out: patient identifier (text), ordered dose rate in milliliters per hour (decimal number), and clinician PIN (text).
4. **Stop pump command** sent out: patient identifier (text).

Incoming flow readings trigger the automatic blockage check, while alarms and commands go back out on the same serial link.

## Safety and Operating Rules
1. **Whenever a flow sensor reading arrives:**
   - Ensure the patient identifier and pressure reading are present and not blank.
   - Ask the blockage detector to inspect the line for that patient using the current pressure.
   - If the line is blocked, immediately stop the pump motor for that patient, trigger the nurse-call alarm citing an occlusion, send an occluded-status pump alarm message, and stop further processing.
   - Otherwise, send a normal infusing-status pump alarm message for that patient.

2. **When a clinician starts an infusion:**
   - Require a non-blank patient identifier, a non-blank dose rate in milliliters per hour, and a non-blank clinician PIN.
   - Check the ordered dose rate against the hospital drug library limits, start the pump motor at that rate for the patient, and send a start-infusion command containing the patient identifier, dose rate, and clinician PIN.

3. **When anyone hits the emergency stop:**
   - Require a non-blank patient identifier.
   - Immediately halt the pump motor for that patient and send a stop-pump command for that patient.

## Bedside Touchscreen
Present one comfortable-spacing screen organized top to bottom with straightforward tabbing. At the top is a centered header with the brand icon and the title "Smart Infusion Pump".

Below the header, provide two stacked sections:
1. **Infusion Order Section:**
   - A text box labeled "Patient ID".
   - A text box labeled "Dose Rate (mL/hr)".
   - A masked password box labeled "Clinician PIN" so entered digits stay hidden.
   - A primary button labeled "Verify & Start Infusion" that runs the drug-library check and starts delivery.
   - A red button labeled "Emergency Stop" that halts delivery immediately.
2. **Status Alerts Section:**
   - When the line is blocked, show a red alert reading "Line occlusion - infusion halted".
   - When running normally, show a green alert reading "Infusing within drug-library limits".

## Visual Appearance
Provide compact spacing (4-pixel unit, 90% text scale) and comfortable spacing (8-pixel unit, 100% text scale). Primary buttons use the accent color at heading emphasis, emergency stop buttons use the danger color at heading emphasis, and input boxes use a clean border with standard padding. The bedside screen uses the primary background color and expands up to 65% of the viewport width.
