# Controlled-Environment Precision Greenhouse Specification

## Purpose
Describe the climate automation, nutrient dosing, fieldbus communication, and grower control screen for a controlled-environment greenhouse. It monitors vapor pressure deficit and carbon dioxide levels across growing zones, automatically triggers high-pressure misting when air gets too dry, and lets growers run nutrient pulses or deploy blackout shade curtains.

## External Subsystems
Four greenhouse hardware subsystems connect to the controller:
- A climate controller using proportional-integral-derivative regulation that evaluates vapor pressure deficit and carbon dioxide levels.
- A solid-state relay bank driving high-pressure misting fogger solenoids.
- A peristaltic nutrient dosing pump regulated by target electrical conductivity.
- A geared motor actuator that opens and closes blackout shade curtains.

## Fieldbus Communication
Zone devices talk over an industrial fieldbus using compact binary object messages encrypted with AES-128.

Four messages travel on the bus:
1. **Zone sensor report** arriving from a growing bay: zone identifier (text), vapor pressure deficit in kilopascals (decimal number), and carbon dioxide concentration in parts per million (whole number).
2. **Climate status update** sent out: zone identifier (text) and status (text, either misting or optimal).
3. **Fertigation command** sent out: zone identifier (text) and target electrical conductivity in millisiemens per centimeter (decimal number).
4. **Shade command** sent out: zone identifier (text).

Incoming sensor reports trigger automatic misting decisions, while status updates and grower commands go back out on the same fieldbus.

## Automation and Grower Rules
1. **When a zone sensor report arrives:**
   - Ensure both the zone identifier and vapor pressure deficit reading are present and not blank.
   - Ask the climate controller to evaluate the zone using the vapor pressure deficit and carbon dioxide levels.
   - If the air is too dry, turn on the high-pressure fogger relay for that zone, send a climate status message saying the zone is misting, and stop processing.
   - Otherwise, send a climate status message saying the zone is optimal.

2. **When a grower runs a fertigation pulse:**
   - Require a non-blank zone identifier and a non-blank target electrical conductivity.
   - Tell the nutrient dosing pump to inject the nutrient mix for that zone at the target conductivity, and send a fertigation command out on the bus.

3. **When a grower deploys blackout shade curtains:**
   - Require a non-blank zone identifier.
   - Tell the shade curtain motor to deploy for that zone, and send a shade command out on the bus.

## Grower Control Screen
Provide a single comfortable-spacing screen arranged top to bottom with natural tab order. At the top is a centered header with the brand icon and the title "Precision Greenhouse".

Below the header, place two stacked sections:
1. **Dosing and Shade Form:**
   - A text box labeled "Zone ID (e.g. BAY-03)".
   - A text box labeled "Target EC (mS/cm)".
   - A primary button labeled "Run Fertigation Pulse" to trigger nutrient dosing.
   - A red button labeled "Deploy Blackout Shade" to close the blackout curtains.
2. **Status Alerts:**
   - While misting, show a blue informational alert reading "High-pressure fogger active".
   - When conditions are ideal, show a green alert reading "VPD and CO2 in target band".

## Visual Appearance
Include compact spacing (4-pixel unit, 90% text scale) and comfortable spacing (8-pixel unit, 100% text scale). Primary buttons use the main accent color at heading emphasis, curtain danger buttons use the danger color at heading emphasis, and input boxes use a standard border and padding. The screen sits on the primary background color up to 70% of the viewport width.
