# Battery Management System (BMS) Printed Circuit Board Specification

## Purpose
Build the software and hardware interface specification for a battery management system circuit board. It needs to monitor battery packs for overheating and unbalanced cells, cut power automatically if a pack gets too hot, balance cells when their voltages drift apart, and give a bench technician a small control screen to shut the pack off manually or start balancing.

## External Hardware Parts It Depends On
The board needs three physical subsystems wired in later depending on the specific hardware build:
- A temperature sensor monitor that reads pack temperatures from negative-temperature-coefficient analog sensors and checks both temperature and lowest cell voltage against safe limits.
- A main power contactor driver (a high-side switch) that can disconnect the entire battery pack from its load.
- A passive cell balancing circuit (a bank of bleed resistors) that drains a small amount of energy from higher-voltage cells so all cells match.

## How Messages Travel on the Board
All communication happens over the circuit board's CAN bus, and every message is protected by a 16-bit cyclic redundancy check so corrupted signals are caught.

Four kinds of messages are sent over the bus:
1. **Cell measurements** coming into the controller: identifies which battery pack is reporting (text), its highest temperature in degrees Celsius (whole number), its lowest single-cell voltage in millivolts (whole number), and the current flowing through the pack in milliamps (whole number).
2. **Fault and status updates** sent out from the controller: identifies which pack (text), its current condition (text, either thermal cutoff, balancing, or normal), and the temperature in degrees Celsius (whole number).
3. **Manual disconnect command** sent out from the controller: identifies which pack (text) and the technician's authorization code (text).
4. **Balancing command** sent out from the controller: identifies which pack (text) and the target cell voltage in millivolts (whole number).

Incoming cell measurement messages feed directly into the automatic safety logic described below. Status updates, manual disconnect commands, and balancing commands all go back out over the same CAN bus.

## Automatic Safety and Control Rules
1. **Whenever new cell measurements arrive:**
   - First check that both the pack identifier and the highest temperature reading were provided and are not blank.
   - Ask the temperature sensor monitor to check the pack identifier, highest temperature, and lowest cell voltage against the allowed safety limits.
   - If the pack is over its temperature limit, immediately open the main power contactor to disconnect the pack, send a fault message over the CAN bus saying this pack is in thermal cutoff along with its temperature, and stop processing.
   - Otherwise, if the cells are out of balance, turn on the passive bleed resistors for that pack using the lowest cell voltage as the reference, send a status message over the CAN bus saying the pack is balancing along with its temperature, and stop processing.
   - Otherwise, the pack is healthy, so send a status message over the CAN bus saying the pack is operating normally along with its temperature.

2. **When a technician requests a manual power disconnect:**
   - Require both a non-blank pack identifier and a non-blank operator PIN.
   - Open the main power contactor for that pack and send a manual disconnect command over the CAN bus carrying the pack identifier and the technician's code.

3. **When a technician starts a passive balancing cycle:**
   - Require both a non-blank pack identifier and a non-blank target cell voltage in millivolts.
   - Start a balancing cycle on the bleed resistor circuit targeting that voltage, and send a balancing command over the CAN bus with the pack identifier and target voltage.

## Technician Bench Screen
The bench operator uses a single compact screen arranged from top to bottom so keyboard tabbing follows the natural reading order. At the top is a centered header with the brand icon and the title "BMS PCB Bench Console".

Below the header, divide the screen into three stacked sections:
1. **Manual Disconnect Section:**
   - A text box labeled "Pack ID (e.g. PACK-01)" for entering which battery pack to control.
   - A hidden password-style box labeled "Operator PIN" so onlookers cannot read the technician's code as it is typed.
   - A red warning button labeled "Open Main Contactor" that triggers the manual disconnect procedure above.
2. **Balancing Section:**
   - A text box labeled "Target Cell Voltage (mV)" for entering the desired cell voltage.
   - A primary blue button labeled "Start Passive Balancing" that triggers the balancing procedure above.
3. **Status Messages Section:**
   - Only show the alert that matches the pack's current state:
     - During a thermal cutoff, show a red alert reading "Thermal cutoff - contactor open".
     - While balancing, show a yellow warning alert reading "Cell bleed resistors active".
     - When healthy, show a green alert reading "Pack voltage & temp nominal".

## Visual Appearance
Use a compact spacing option (4-pixel base unit, slightly smaller 90% text scale) and a comfortable option (8-pixel base unit, normal 100% text scale). Primary buttons use the main accent color with heading-level emphasis, destructive warning buttons use the danger color with heading-level emphasis, and text boxes use a light border with standard inner padding. The screen sits on the primary background color and expands up to 70% of the viewport width.
