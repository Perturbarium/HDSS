# Arena Live Audio and Stage Lighting Rig Specification

## Purpose
Describe the safety protection and show-control software for a live arena concert rig combining amplified audio racks and stage lighting. It monitors amplifier peak levels in real time, engages a brickwall limiter immediately if an amplifier starts clipping, lets the front-of-house operator fire timed lighting cues, and provides an emergency button to turn all house lights to full brightness.

## External Subsystems
Two show-control subsystems connect to this controller:
- A digital signal processing audio matrix over Dante that measures amplifier headroom and engages brickwall peak limiting.
- A lighting console node speaking sACN and Art-Net that recalls timed DMX lighting cues and overrides all fixtures to full house lights.

## Show Network
All control traffic travels over an isolated show network VLAN using Open Sound Control messages.

Four messages travel on the network:
1. **Amplifier peak telemetry** arriving from racks: rack identifier (text), peak level in decibels (decimal number), and amplifier temperature in degrees Celsius (decimal number).
2. **Rig status update** sent out: rack identifier (text) and status (text, either limiter tripped or show ready).
3. **Lighting cue command** sent out: cue number (text) and fade duration in milliseconds (whole number).
4. **House lights command** sent out: rack identifier (text).

Incoming amplifier telemetry drives the automatic limiter protection, while status updates and operator commands go back out on the show network.

## Protection and Show Control Rules
1. **When amplifier peak telemetry arrives:**
   - Ensure both the rack identifier and peak decibel reading are present and not blank.
   - Ask the audio limiter to check headroom for that rack using the peak reading.
   - If the amplifier is clipping, engage the brickwall limiter for that rack, send a rig status message saying the limiter tripped, and stop processing.
   - Otherwise, send a rig status message saying the rack is show ready.

2. **When the operator fires a lighting cue:**
   - Require both a non-blank cue number and a non-blank fade time in milliseconds.
   - Ask the lighting console to recall that cue with the requested fade duration, and send a lighting cue command on the show network.

3. **When the operator triggers emergency house lights:**
   - Require a non-blank rack identifier.
   - Tell the lighting console to force all house lights to full brightness, and send a house lights command on the show network.

## Front-of-House Control Screen
Create a compact operator screen laid out from top to bottom in reading and tab order. At the top is a centered header with the brand icon and the title "FOH Audio & Lighting Rig".

Below the header, show three stacked sections:
1. **Lighting Cue Section:**
   - A text box labeled "DMX Cue Number".
   - A text box labeled "Fade Time (ms)".
   - A primary button labeled "Fire Lighting Cue" to recall the cue.
2. **Emergency Safety Section:**
   - A text box labeled "Amp Rack ID".
   - A red button labeled "Emergency House Lights Full" to force house lights on.
3. **Status Alerts:**
   - When a limiter trips, show a red alert reading "DSP brickwall limiter engaged".
   - When all racks are healthy, show a green alert reading "Racks nominal - show ready".

## Visual Appearance
Include compact spacing (4-pixel unit, 90% text scale) and comfortable spacing (8-pixel unit, 100% text scale). Primary buttons use the main accent color at heading emphasis, emergency danger buttons use the danger color at heading emphasis, and input boxes use a standard border and padding. The console sits on the primary background color up to 70% of the viewport width.
