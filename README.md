# Guided Probe

A guided electronics diagnosis and repair workstation, built in the open.

**Status: development project. Not a qualified instrument.** Nothing here has been built, calibrated or tested as physical hardware.

## What it is and who it is for

Guided Probe helps a person find a fault in a piece of electronics one small test at a time. For every test it says what to measure and **why**, then checks the reading against what is expected. The aim is to make electronics diagnosis and repair easier to learn and more accessible, so fewer devices end up as e-waste.

It is for repair learners, hobbyists and repair-minded engineers. It is software first. The hardware (a meter, supply and load carrier boards around an ESP32) is at the design stage only.

## What it looks like

The screenshots come from the built-in demo. All data is synthetic: a test card, a simulated meter and made-up readings. No real device, photo or person is shown.

![Start view: a guided step and its "Why this test" explanation](docs/screenshots/01-start-1440.png)
*Start view. The first step, with the "Why this test" explanation. Synthetic data.*

![Measurement in progress](docs/screenshots/02-measuring-1440.png)
*A simulated measurement in progress, with a live Stop button. Synthetic data.*

![Sequence complete](docs/screenshots/03-complete-1440.png)
*The result view and measurement history after the simulated sequence. Synthetic data.*

![Camera evidence panel](docs/screenshots/05-camera-panel-1440.png)
*The camera evidence panel (off until enabled; nothing is uploaded). No camera is used in the demo.*

![Narrow layout](docs/screenshots/03-complete-400.png)
*The same interface at 400 px wide. Synthetic data.*

More: `docs/screenshots/` also holds the start view at 400 px and the expanded "Details" and "Image provenance" views.

## What works today, and what does not

Works (from the repository's own records and the runs described here):

- The Python software runs a guided session in simulation: a step plan, a "why this test" text for every step, expected ranges, a simulated meter, stability checks and a measurement history written as JSONL.
- Photo import keeps the original bytes and binds probe markers to the image hash. Markers must be placed and verified by a person.
- Offline OBD-II style data decoding (`car-module/`), with no connection to any vehicle.
- Tests: **168 software tests ran in this release tree, 167 passed and 1 is skipped** (it needs a private case record that is not published). Run with Python 3.14.6.
- The seven stage-F development boards (controller, HMI, four-layer ADC, signal isolator, hardware latch, load, load monitor) have KiCad sources and recorded KiCad ERC/DRC results (`stage-F/native-checks/`). The stage-F notes report zero violations and zero unconnected items for them. Earlier stage boards are historical checkpoints and some still had open connections. KiCad was not re-run when this release was prepared, so treat those results as the project's records.
- The HMI firmware sketch has a recorded compile result (`stage-F/firmware-build/manifest.json`). The build outputs are not included.

Does not work or does not exist:

- No hardware has been fabricated, flashed, powered or tested. No physical testing has been done.
- The boards are development designs. They are not fabrication-ready: no Gerbers, no qualified parts list, no safety review.
- Firmware has never run on a board. It enables no measurement or energy-control output.
- Automatic reading of a board photo, AI inference and guided probe-point suggestions are not implemented.
- The instrument adapters (for example the OpenOSC command adapter) have never been tested against a real instrument.

## Quick start

Requirements: Python 3 (tested with 3.14.6) and the Pillow package, which the photo code and its tests import. Everything else is the standard library. Nothing needs a network.

From the `software/` folder:

```
python -m unittest -v
python workstation.py --demo --output demo-measurements.jsonl
python visual_app.py --demo
```

- The tests should end with `Ran 168 tests` and `OK (skipped=1)`.
- The command-line demo prints a short JSON summary with `"status": "SIMULATED"` and `"stable_value": 21.0018`, and writes the readings to the file you name.
- `visual_app.py --demo` starts the local interface at http://127.0.0.1:8765 (it prints this address). Press Ctrl+C to stop it.

Read `software/README.md` before writing a real instrument transport.

## How it is organised

| Path | What it holds |
|---|---|
| `software/` | The Python application, local browser interface (`software/visual/`), simulator, transports, tests |
| `firmware/` | ESP32 Arduino sketches: a guard console and an encoder/OLED panel |
| `hardware/` | Editable block-level architecture drawing (KiCad), not a component-level schematic |
| `stage-C/` | First KiCad development boards, enclosure CAD, calculations |
| `stage-D/` | Four boards with native ERC/DRC, an isolated signal board, unpowered fit-print meshes |
| `stage-E/` | Dual-mode (manual or AI-assisted) panel with encoders and OLED, protocol, HMI board |
| `stage-F/` | Current stage: seven development boards (controller, HMI, ADC, isolator, hardware latch, load, load monitor), checks, power telemetry |
| `car-module/` | Offline vehicle data decoding stage 0 and its audit notes |
| `references/MartinD-MIT/` | Third-party EAGLE reference files, kept under their original MIT licence |
| `docs/screenshots/` | The demo screenshots above |
| Root `*.md`, `*.json`, `*.csv`, `*.html`, `*.pdf` | Engineering report, reference standard, protocol, protection study, source manifest, bills of materials and checkpoints |

Some older notes mention files that are not in this release; those links may be dead.

![Block diagram](block-diagram.png)

*The block diagram: separate galvanic domains for host, controller, meter and power. Source: `block-diagram.svg`.*

## Hardware

The boards are KiCad design files generated by the scripts in each stage folder. Open the `.kicad_pro` files with KiCad 10 (the files were produced with KiCad 10.0). Each board folder, for example `stage-F/electronics/load_cc/`, holds the schematic, the PCB layout, a small local symbol and footprint library (`GP.kicad_sym`, `GP.pretty`) and a netlist. Schematic PDFs and board previews are in the `previews/` folders. ERC/DRC logs and JSON results are in the `native-checks/` folders. Enclosure parts are STEP, STL and 3MF files in the `mechanical/` folders.

**Do not fabricate or power any of this yet.** The designs are development drafts with open safety work, including the fault protection for a 450 V / 470 uF accident case. See [SAFETY.md](SAFETY.md).

## Vision roadmap

Goal: open vision features for guided repair. These are planned, not built.

1. Done: import an original photo, keep its bytes and hash, draw hash-bound overlays.
2. Done: a person marks probe points; unverified photos cannot carry diagnostic markers.
3. Planned: read a board photo and propose candidate points for a person to confirm.
4. Planned: guide the probe to the next point and check the contact.
5. Planned: tie photo evidence to the step plan, with every AI suggestion kept outside the hardware safety limits.

## Safety

Not a qualified instrument. No mains connection. No energized operation. No vehicle operation. Hardware is not fabrication-qualified. Full text: [SAFETY.md](SAFETY.md).

## Contributing, security, conduct

- [CONTRIBUTING.md](CONTRIBUTING.md): how to help, and the rules for honest claims.
- [SECURITY.md](SECURITY.md): how to report a vulnerability.
- [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md): be respectful and keep it about the work.

## Licences

- Software and software documentation: MIT, see [LICENSE](LICENSE).
- Original hardware design files: CERN-OHL-P-2.0, see [LICENSES/CERN-OHL-P-2.0.txt](LICENSES/CERN-OHL-P-2.0.txt).
- Third-party material keeps its own licence and notices (`references/MartinD-MIT/`, MIT, Martin Danek).

[LICENSING.md](LICENSING.md) says which folder falls under which licence.

## What is intentionally not included

- Third-party schematics, service manuals and reference designs that we have no licence to share.
- Case records and photos of devices people brought in for repair.
- The PDF copy of the engineering report (it embeds shop links); the Markdown and HTML copies are included.
- Anything about immobilisers, key programming or key cloning. The project is for fixing and diagnosing only.

## Maintainer

Alimango Studios.
