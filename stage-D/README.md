# Stage D implementation checkpoint — NOT COMPLETE

VERIFIED: actual implementation continued without a cost gate. Electrical/thermal operating approval remains false. The unpowered dimensional-fit print release is separate and explicitly authorized by the Stage D request.

## Implemented

- VERIFIED: KiCad 10.0.8 installed as project tooling from the official signed installer. Four native schematic ERC runs pass: controller, ADC, preliminary load and isolated ADC signal interface. Actual reports and logs are in native-checks/. These checks do not establish analog correctness or safety qualification.
- VERIFIED: controller/ADC routing advanced onto two copper layers, with return planes and stitch vias. DRC is RUN and FAILING: controller 2, ADC 12, load 48 and signal isolator 28 unconnected items. Native schematic/PCB parity checks now report zero mismatches for all four boards after synchronizing hierarchical net names, explicit NCs and board-only mounting holes. Current reports contain no other reported violations, but default ignored checks include missing courtyards. Footprint/body/courtyard and physical qualification remain open. No rule was disabled to declare a pass. Final native reports and native-derived connectivity supersede generator attempt counters.
- VERIFIED: electronics/isolation_signal/ contains a new component schematic and partial PCB for two ISO7741DWR digital isolators, pin-level connectivity and local libraries. It carries five forward ADC control lines and two reverse data/status lines across separate grounds. UNVERIFIED: isolated power, harnesses, final barrier spacing/working voltage and complete system fault behavior. This is not a complete isolation/protection module. The non-F parts default high; no safety-critical excitation permission is routed through this interface.
- VERIFIED: unpowered-fit/ contains 25 enclosure parts in STL and 3MF, plus an independent warning tag. Only inert boards/dimensional surrogates may be fitted. No energized electronics or hot components. RELEASE.json records mesh hashes, print envelopes and false electrical authorization. The common Stage C design and its 80 nominal CAD checks remain the source. These files do not approve an operating instrument enclosure.
- VERIFIED: software/visual_app.py runs a real local web interface with original-image hash-bound overlays, expected ranges, stable reading capture, history, automatic within/outside branches and local stop. visual-interface.png shows the completed two-step SIMULATED test-card sequence. No charger photograph was synthesized and no real diagnosis was claimed. The current validated importer accepts PNG; JPEG orientation/import and AI planning remain incomplete.
- VERIFIED: software/instrument_services.py implements exact previously commissioned USB-device matching, automatic connect/disconnect supervision, read-only measurement monitoring, bounded source/load setpoint builders and explicitly parameterized waveform decoding. Unknown/uncommissioned ports remain closed. pyserial is optional and no physical instrument was opened. Discovery is a service available for integration; the demo UI currently uses its simulator, not live discovery.
- VERIFIED: software/measurement_math.py implements host-side range hysteresis, lead-corrected resistance, leakage-corrected constant-current capacitance and complex ESR fixture correction. These are estimators, not completed analog measurement circuits. Parallel in-circuit paths can mask capacitor faults. Continuity/diode hardware and complete autoranging are still open.

## Validation and calculations

VERIFIED: 44 software tests, 11 retained Stage C engineering-source tests and 5 Stage D artifact tests passed locally (60 distinct tests). The fresh 44-test software rerun used the owner's shared suite lock and passed in 2.047 s. HTTP integration tests exercise the real local server. STL triangle counts, 3MF mesh content, mesh hashes and independent print-release flags are checked. These tests do not prove electrical performance.

VERIFIED arithmetic with UNVERIFIED physical assumptions: protection_calculations.py/json evaluates the unchanged 47.5875 J fault scenario and an ideal air energy balance. A 100 W load plus 16.67 W assumed source loss needs approximately 14.06 CFM at an assumed 15 C air rise before pressure loss/recirculation corrections. This is not a fan selection or thermal pass. The HV bleeder calculation is a sensitivity study, not an implemented or authorized 450 V discharge function.

UNVERIFIED: FR PC-ABS/PC material end-use qualification. MATERIALS.md records manufacturer claims and missing report/process/thickness data. Generic ABS or material labels do not establish flame resistance.

## Run and inspect

```
python software/visual_app.py --demo
```

Open http://127.0.0.1:8765 and click Start sequence once. Stable readings record and advance automatically. The test card and all readings are explicitly synthetic. The on-screen stop is not a physical emergency cutoff.

Native reports can be regenerated with `python stage-D/native_check.py`; the project-local KiCad tools are required and excluded from the archive. The runner returns failure while DRC is incomplete. Fit meshes can be rebuilt with `.tooling/cad/Scripts/python.exe stage-D/fit_prototype.py` using CadQuery 2.8.0. Actual source/library/PCB/PDF and mechanical previews are included. Development scripts that regenerate schematics overwrite Stage D edits; retain the supplied snapshot and rerun routing/native review after changing the source. Native KiCad and CadQuery tools are not included in the downloadable archive.

## Remaining before a complete functional workstation

BLOCKED energized release: the independent 450 V charged-capacitor guard, isolated power and USB, energized-input inhibit, relay break-before-make switching and safe source/meter separation are not complete. No fault survival is claimed.

UNVERIFIED/incomplete implementation: resistance/continuity/diode/capacitance/ESR excitation and switching circuits, physical calibration and contact validation; independent load total-current/power/overtemperature/fan-failure latching and MOSFET SOA/loop stability; source reverse blocking/cutoff and independent output sensing. The earlier load's approximately 2.645 A per-branch trip remains inadequate as a total 5 A/100 W guarantee.

UNVERIFIED/incomplete: physical 0–30 V/5 A/150 W source, dual-channel 50 MHz acquisition and generator hardware. This checkpoint advances their software interfaces only. Generator output envelope remains OPEN, so generator output commands are blocked. No engineering specification has been reduced to fit cost.

BLOCKED physical fit claim: the prototype checks the existing three-board mechanical envelope. The new isolation board is not integrated into that enclosure/tray stack yet; reserved module spaces are not measured hardware. Before energized enclosure release, complete component selection, mounting/airflow integration, native PCB checks, tolerance/fit tests and thermal/electrical qualification. Charger photographs and verified point identities are still absent, so no charger-specific plan or diagnosis can run.
