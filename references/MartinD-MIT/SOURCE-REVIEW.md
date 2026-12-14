# Part-level source inspection

VERIFIED from the pinned original hardware/v15.sch XML, rather than a marketing description:

- Main controller U1 is declared STM32F373CCT6.
- Circuit includes 74*1G3157 analog switch devices, INA199, an MCP1501 reference and MCP6072 dual op amp.
- Current shunts R9 and R10 are labelled 0R005 and 0R050.
- F1 is labelled 2.5 A QUICK. This label alone establishes no DC interrupt rating or capacitor-fault coordination.
- C17, C18 and C20 are labelled TBD. Do not turn these into guessed capacitor values in a manufacturing BOM.
- A 5110 display, local momentary buttons and a DPDT switch are present. This does not meet the requested headless automatic-control architecture unchanged.

UNVERIFIED engineering implications: this is an integrated MCU-based instrument, not a plug-in precision ADC with a drop-in ESP32 replacement. Replacing U1 requires rechecking acquisition, reference levels, calibration, pin timing and analog switching. The isolation reference needs its own barrier/power-path review. Neither the MIT licence nor possession of complete schematics establishes safety or accuracy.

BLOCKED: an ESP32-port schematic, exact software-selected ranges, all fault-protection ratings and fabricated-board verification. The existing source is provided to avoid redrawing from a photograph and to give a concrete permissive starting point; it is not released as the workstation carrier.
