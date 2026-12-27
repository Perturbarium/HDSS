# Spacecraft Orbital Thruster Guidance, Navigation, and Control Specification

## Purpose
Describe the onboard pointing and thruster control logic, radio link, ground mission-control console, and hardware interfaces for a spacecraft. It continuously checks whether the star tracker still has a reliable pointing lock, automatically puts the spacecraft into a sun-pointing safe spin if lock is lost, and lets ground operators fire timed cold-gas thruster burns or manually trigger safe mode.

## External Subsystems
Three spacecraft subsystems connect to this controller:
- An attitude estimator powered by a star tracker and Kalman filter that reports whether pointing lock is valid.
- Brushless momentum reaction wheels capable of spinning the spacecraft into a stable sun-pointing safe orientation.
- Cold-gas solenoid thruster valves that fire timed pulses along a requested spacecraft body axis.

## Radio Link
Ground and spacecraft exchange messages over a radio signal link using CCSDS space-packet framing encrypted with AES-256-GCM.

Four messages travel over the radio link:
1. **Star tracker frame** coming down from the spacecraft: spacecraft identifier (text), pointing error in degrees (decimal number), and angle to the sun in degrees (decimal number).
2. **Attitude status** sent down from the spacecraft: spacecraft identifier (text) and current status (text, either safe mode or locked).
3. **Delta-V burn command** sent up from the ground: spacecraft identifier (text), thrust axis (text), and burn duration in milliseconds (whole number).
4. **Safe mode command** sent up from the ground: spacecraft identifier (text).

Downlink star tracker frames drive the automatic pointing monitor, while attitude updates and ground commands flow over the corresponding uplink and downlink paths.

## Flight Control Rules
1. **Whenever a star tracker frame arrives:**
   - Check that both the spacecraft identifier and the pointing error are present and not blank.
   - Ask the attitude estimator whether the spacecraft still has a valid pointing lock.
   - If lock has been lost, command the reaction wheels into a sun-pointing safe spin, send an attitude status message indicating safe mode, and stop processing.
   - Otherwise, send an attitude status message confirming the star tracker is locked.

2. **When ground control requests a delta-V thruster burn:**
   - Require a non-blank spacecraft identifier, thrust axis, and burn duration in milliseconds.
   - Command the cold-gas thruster valve to fire for the requested duration along that axis, and send the delta-V burn command up over the radio link.

3. **When ground control commands safe mode:**
   - Require a non-blank spacecraft identifier.
   - Command the reaction wheels into a sun-pointing safe spin and send a safe mode command up over the radio link.

## Ground Mission Control Screen
Create a compact mission-control screen arranged top to bottom with document-order keyboard navigation. Start with a centered header showing the brand icon and the title "Orbital Thruster GNC".

Below the header, place two stacked sections:
1. **Burn and Abort Form:**
   - A text box labeled "Spacecraft ID".
   - A text box labeled "Thrust Axis (+X/-X/+Y/-Y/+Z/-Z)".
   - A text box labeled "Burn Duration (ms)".
   - A primary button labeled "Execute Delta-V Burn" to trigger the burn command.
   - A red button labeled "Command Safe Mode" to trigger immediate safe mode.
2. **Status Alerts:**
   - In safe mode, show a red alert reading "Safe mode - sun-pointing spin".
   - When locked on stars, show a green alert reading "Star tracker locked".

## Visual Appearance
Define compact spacing (4-pixel unit, 90% text scale) and comfortable spacing (8-pixel unit, 100% text scale). Primary buttons use the accent color at heading emphasis, safe-mode danger buttons use the danger color at heading emphasis, and input boxes use a standard border and padding. The console sits on the primary background color up to 70% of the viewport width.
