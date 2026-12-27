# Cable-Stayed Bridge Structural Health Monitoring Specification

## Purpose
Describe a monitoring and safety control system for a cable-stayed bridge. It listens to structural strain and wind sensors, watches for dangerous resonance or overload, activates tuned mass dampers when needed, closes traffic barriers to keep vehicles off an overloaded span, and gives structural engineers a small control screen to intervene manually.

## External Subsystems
The system expects three field subsystems to be connected for each bridge installation:
- A vibration and load analyzer that processes raw strain measurements using frequency analysis to decide whether a span has crossed its safe design limit.
- A tuned mass damper actuator controller that can engage damping and adjust its damping percentage.
- A programmable logic controller driving the roadway traffic barrier relays so lanes can be physically closed off.

## Sensor Bus Communication
Field devices communicate over an industrial serial bus using the Modbus protocol with 16-bit cyclic redundancy checks for error detection.

Four message types travel on the bus:
1. **Strain readings** coming from bridge sensors: which span is reporting (text), the strain value in microstrain (decimal number), and the wind speed in meters per second (decimal number).
2. **Span safety alerts** sent out: which span (text) and its status (text, either critical load or safe).
3. **Lane closure commands** sent out: which span (text) and the reason for closing it (text).
4. **Damper adjustment commands** sent out: which span (text) and the damping percentage (whole number).

Incoming strain readings drive the automatic safety logic, and all alerts and control commands go back out on the same bus.

## Automatic and Manual Operating Rules
1. **When a new strain reading arrives:**
   - Make sure both the span identifier and the strain measurement are present and not blank.
   - Ask the vibration analyzer to evaluate the span's load using the strain reading and wind speed.
   - If the safe limit was exceeded, engage the tuned mass damper for that span, drop the roadway traffic barriers for that span, send a critical-load alert message on the bus, and stop processing.
   - Otherwise, send a safe-status alert message on the bus for that span.

2. **When an engineer manually closes a lane:**
   - Require both a non-blank span identifier and a non-blank closure reason.
   - Drop the roadway traffic barriers for that span and send a lane closure command on the bus carrying the span and the reason.

3. **When an engineer manually tunes wind damping:**
   - Require both a non-blank span identifier and a non-blank damping percentage.
   - Set the damper actuator's damping ratio for that span and send a damper command on the bus carrying the span and the chosen percentage.

## Engineering Control Screen
Provide a single compact control screen laid out from top to bottom with natural reading and tab order. Start with a centered header containing the brand icon and the title "Bridge Structural Monitor".

Beneath the header, show three stacked sections:
1. **Lane Closure Section:**
   - A text box labeled "Span ID (e.g. MAIN-WEST)" for choosing the bridge span.
   - A text box labeled "Closure Reason" for recording why the span is being closed.
   - A red button labeled "Close Span & Drop Barriers" that executes the manual lane closure rule.
2. **Wind Damper Section:**
   - A text box labeled "TMD Damping Ratio (%)" for entering the desired damping ratio.
   - A primary button labeled "Engage Tuned Mass Damper" that executes the wind damping rule.
3. **Status Alerts Section:**
   - When the span is under critical load, show a red alert reading "Critical resonance - barrier closed".
   - When the span is safe, show a green alert reading "Modal strain within design envelope".

## Visual Appearance
Support compact spacing (4-pixel unit, 90% text scale) and comfortable spacing (8-pixel unit, 100% text scale). Primary buttons use the main accent color with stronger emphasis, red danger buttons use the danger color with stronger emphasis, and input boxes have a subtle border and comfortable padding. The screen sits on the primary background color and fills up to 70% of the available width.
