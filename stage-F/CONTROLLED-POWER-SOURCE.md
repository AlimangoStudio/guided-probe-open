# Controlled power source clarification — 2026-12-07

**VERIFIED — owner instruction:** Build our own controlled source that complements the tester and software. Its purpose is to power the device under test while that device remains disconnected from the wall. The linked MECHANIC G-POWER is a product reference, not a request for a separate general-purpose charging station. This clarification supersedes that interpretation.

**VERIFIED — retained requirements:** The bench output remains 0–30 V DC, 5 A maximum, 150 W maximum. The reference listing's advertised 160 W is not authority to change these limits. One ESP32 remains the application controller. Use the same Windows controls, command interface, STOP and independent safety chain. No additional application MCU, port count, wireless charging pad or display specification is approved by the product link.

## Power path under development

Isolated AC/DC front end → protected low-voltage DC bus → programmable CV/CC converter → independent hardware voltage/current limits and fault latch → normally-open output disconnect and reverse-current protection → independent output sensing → identified DUT rail.

**UNVERIFIED — proposed implementation:** Evaluate a qualified external isolated AC/DC adapter first, alongside enclosed commercial AC/DC modules and custom alternatives. The source itself still requires upstream electrical power. An external adapter can keep mains circuitry outside the home-assembled instrument; it does not establish isolation between every DC output. Any integrated mains front end requires separate engineering qualification. A custom GaN mains stage is not selected merely because the reference product uses GaN.

**BLOCKED — implementation release:** The final front end, converter, protection devices, isolation arrangement, connector ratings and thermal design have not been qualified. Existing `power-architecture.json`, `power-alternatives.csv` and the disabled-on DPS adapter remain development inputs. This document is not a fabricated or working power module.

**UNVERIFIED — USB charging branch:** Evaluate negotiated USB outputs as a distinct branch if needed for DUT testing. USB source controllers must negotiate supported profiles; arbitrary bench voltage must never be applied to a USB connector. Port count and shared-power allocation remain open. A sink-only PD trigger cannot act as a charger source.

## What a mains device test can establish

**VERIFIED — owner confirmation:** Controlled power is introduced only when further probing needs it. Continuity uses the meter's own bounded excitation with the bench source OFF. Do not energize a rail from the separate source merely to measure continuity. Powered voltage probing is a separate test state; switching back requires source disconnection and independently confirmed residual-voltage clearance. This distinction does not reduce the existing source specifications.

**VERIFIED — electrical scope:** This low-voltage source can power only a compatible, verified low-voltage circuit section. It cannot operate a device's 110/230 V mains input. Secondary-rail testing does not verify its rectifier, primary switch, isolation transformer or complete AC/DC operation. No AC inverter or high-voltage supply has been added to scope.

**UNVERIFIED — actual MECHANIC case:** The previously reported 21 V marking is not a verified injection voltage, polarity or pinout. Original photos and connection evidence remain absent. Do not assign either J3 pin from the resistance readings. Preserve the existing diagnostic case and its observations; the new product reference does not establish that case's model identity.

**BLOCKED — injection:** Prove safe primary-capacitor state, source separation, residual voltage, backfeed behavior and incompatibility interlocks before an injection test. A floating output alone cannot make arbitrary external probe connections safe. Resistance, continuity and other excitation modes must be disabled on an energized DUT. Powered monitoring needs its own qualified isolated sensing path; the supply cannot be wired internally into the meter input.

**VERIFIED — capacity arithmetic:** The existing 100 W load cannot qualify the source at 150 W continuously. Full-load source qualification requires a separately rated test load. At an assumed 90% converter efficiency, 150 W output requires about 166.7 W converter input, before control power and margin; actual efficiency and thermal performance remain UNVERIFIED.

## Implementation delivered with this clarification

`software/power_routing.py` implements offline power-plan screening using the existing source limits and mandatory one-line learning purpose. It rejects mains and unimplemented USB routes, preserves unknown connection evidence and never grants output enable. Its tests use synthetic fixtures, not invented MECHANIC test points. It is not yet connected to the visual application's execution loop or a hardware interlock.

## Reference evaluation

**VERIFIED — manufacturer documentation:** [TI TPS25751](https://www.ti.com/product/TPS25751) documents USB-C PD control and managed power paths. The specific [TPS25751EVM](https://www.ti.com/tool/TPS25751EVM) is rated up to 60 W source / 100 W sink; that EVM is not a validated 100 W source. A controller's power-path rating does not qualify the complete converter or multiport system.

**UNVERIFIED — procurement and reuse:** Philippine stock, online marketplace prices, complete module performance and redistribution terms for any downloaded vendor design files have not been established. No TI files or third-party implementation code were copied into this change. Compare reference designs, commercial modules, lower-cost equivalents, second-hand instruments, recovered hardware and custom PCBA before selecting a design.

**UNVERIFIED — product internals:** [Owner-supplied MECHANIC reference]([marketplace listing link removed]). Listing access and manufacturer schematic were unavailable; its internal circuits, real continuous rating and software-control capability are not verified.

Fabrication, energized operation and physical qualification remain BLOCKED. No components were ordered and no hardware was flashed.
