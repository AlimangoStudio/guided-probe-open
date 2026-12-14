# Stage F development review - incomplete

Read `../CHECKPOINT.md` for the current owner requirements and remaining work.
These files are editable development sources, not manufacturing or operating releases.

PR3 camera capture evidence is recorded in `pr3-browser-review.json` with hashes
of the five reviewed browser/server sources. It covers synthetic media only; see
`../software/VISUAL-EVIDENCE.md` for delivered behavior and remaining scope.
The sequential publication checks pass 145 Python tests and 17 camera JavaScript
regressions. No camera or hardware qualification is granted.

## Current boards

| Board | Native ERC | Native DRC | Status |
|---|---|---|---|
| Controller | Pass | Pass; zero opens/parity errors | Prior Stage F routing retained |
| Two-encoder HMI | Pass | Pass; zero opens/parity errors | 34 prior opens resolved |
| Original two-layer ADC | Pass | Fails: 12 opens | Historical routing retained for comparison |
| Four-layer ADC | Pass | Pass; zero opens/parity errors | Dedicated internal ground, local bypasses and remaining routes complete |
| Four-layer signal isolator | Pass | Pass; zero opens/parity errors | Split ground/supply planes and central copper-free strip |
| Hardware fault latch | Pass | Pass; zero opens/parity errors | New low-current power-domain circuit; physically unqualified |
| Revised load | Pass | Pass; zero opens/parity errors | Selected development power parts, explicit wide power routing, separate Kelvin nets and monitor harness |
| Independent load monitor | Pass | Pass; zero opens/parity errors | Analog total-current/power trip prototype; physical validity/cutoff behavior unqualified |

The HMI schematic and nets are unchanged from Stage E. A router defect allowed
same-net drills too close together; the router now screens drill spacing independent
of net identity. The first attempt produced native hole-spacing warnings, and the
corrected routing passes with the existing rules. It is a two-encoder board; four-knob
firmware and panel mockups do not add another two encoders to this carrier.

Native reports retain their ignored-check lists. Missing courtyards, actual part bodies,
RF/analog performance, harnesses and system safety require separate qualification.
No native rules were relaxed to obtain these results.

## ADC layout direction

The new ADC variant follows the layout direction in the [TI ADS1262 datasheet,
sections 11.1 and 12.1](https://www.ti.com/lit/ds/symlink/ads1262.pdf): a dedicated
ground layer and short bypass connections. It retains the schematic and 100 x 80 mm
board outline, adds an internal METER_0 plane, and relocates the main AVDD, DVDD
and BYPASS capacitors. Their signal-terminal distances to the ADC are approximately
2.38, 1.95 and 2.23 mm. The 2.5 mm placement screen is our draft target, not a TI
numeric limit, complete loop-length measurement or performance guarantee.

Local C4-to-AVDD/AVSS, C6-to-DVDD and C3-to-BYPASS paths, ground attachments and
the remaining nets are now routed. Input/PGA/reference capacitor placement was
advanced and staggered SPI escapes resolve the previous package-pin congestion.
In1.Cu remains ground-only; signals use F.Cu, B.Cu and In2.Cu. Current native checks
report zero opens and violations. Stackup/impedance, return-current behavior, actual
component bodies and analog accuracy remain unqualified. The original two-layer
board's 12-open result is retained as a comparison baseline.

## Isolation and fault retention

The signal-isolation board now uses separate ground and supply planes for controller
and meter domains, with a nominal 7.8 mm central strip free of PCB copper. Supply and
ground attachments were completed before routing the 14 digital connections. Native
checks and explicit geometry tests pass. No system insulation/working-voltage rating
is assigned; isolated power, harnesses and physical qualification remain open.

[Hardware fault-latch notes](HARDWARE-FAULT-LATCH.md) describe the new component
schematic and routed board, fault-dominant physical reset, startup inhibit and revised
load harness. [Load power-layout notes](LOAD-POWER-LAYOUT.md) record the correction
of the former 52-open board and power-part geometry. The branch threshold is now
4.748 A nominal. [Independent monitor notes](INDEPENDENT-LOAD-MONITOR.md) describe
the new analog current/power trips and their conditional error budget. Both boards
have clean native connectivity, but rail/reference/sense validity, thermal/fan,
source/input guards and physical qualification remain incomplete. This is not a
commissioned 100 W load.

[General-purpose targets](GENERAL-PURPOSE-TARGETS.md) record the owner's request to
optimize beyond small electronics, with a bench-class generator and interchangeable
AC/DC clamp profiles. They are engineering recommendations, not purchased or
physically qualified capabilities.

## Evidence and reproduction

- `native-checks/`: source-hashed native reports, logs and ignored checks.
- `previews/`: native exports of the current development boards.
- `electronics/meter_adc_four_layer/placement-review.json`: placement coordinates,
  local routes, draft targets and unchanged false release flags.
- `REVIEW-MANIFEST.json`: hashes of the current Stage F, software and firmware files.
- `review-verification.json`: evidence integrity results; stage completion and all
  hardware-release flags remain false even when integrity verification succeeds.

Run `python stage-F/check_hmi.py` for the HMI or add
`--board meter_adc_four_layer` for the incomplete ADC candidate. The ADC native
check must return failure while it has opens. Run `python stage-F/verify_review.py`
to verify current evidence and refresh the review manifest.

Targeted checks cover board geometry/native evidence, bounded routing and back-layer
stubs, isolation-domain separation, hardware-latch logic/exported netlists, load-limit
release rejection, and stale evidence. Run KiCad-related tests with its bundled Python;
the latch/limit/evidence tests use normal Python. The software suite remains the prior
101-test run; no software implementation changed during this board work.

BLOCKED: complete input protection and independent energy interlocks, isolated power,
load SOA/thermal design and routing, source sensing/cutoff, full measurement excitation,
scope/generator hardware, and physical calibration/qualification. No parts ordered,
hardware flashed or energized tests performed. Publication of the current unfinished project does not change hardware release status.
