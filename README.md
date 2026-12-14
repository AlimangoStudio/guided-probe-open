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

## Photo to probe guide (experimental)

Manual mode for beginners: take a photo of an opened, **unplugged** board, and the software shows where the red and the black probe of an ordinary multimeter go, how to set the meter, and what the screen should show. You type each reading; the software says what it means, and at the end names the likely bad part and says honestly when the repair needs more than basic skills.

![Checking the suggested markers on the demo board](docs/screenshots/06-photo-guide-confirm-1440.png)
*Each suggestion shows its confidence and needs a "Yes" (or a moved marker) before it becomes a step. Demo board drawing, not a real product.*

![A guided check: meter dial, lead sockets, probe markers and the expected reading](docs/screenshots/07-photo-guide-reading-1440.png)
*One check: the dial setting is drawn, the red and black markers sit on the photo, and the expected range is in plain words.*

![Result: the suspect part ringed on the photo](docs/screenshots/08-photo-guide-summary-400.png)
*When a check fails the photo zooms onto the part it suspects, with a pulsing ring and the badge "LIKELY FAULTY PART". Several failures get lettered rings (A, B) and "Show the whole board" shows them all at once. A check with no part marker rings its two probe points instead.*

![Two failed checks, whole board](docs/screenshots/13-photo-guide-two-suspects-1440.png)
*Two failed checks on the demo board: A and B ringed, each result row says "see A on the photo". The numbered results list is the record a later analysis will read.*

### Camera (live preview, still photo, recording)

The guide always runs on the computer's screen. Any camera that computer can see (built-in, USB webcam, or a phone presented as a webcam) is only a camera. In step 1 "Use the camera" shows a live preview (with a selector when there are several cameras; the last choice is remembered), "Take photo" takes a still at the highest resolution the device gives, and "Use this photo" sends it through the same upload and validation as a chosen file, with the source recorded as `CAMERA_STILL` in the photo identity. The file picker stays as the fallback. After a still, a focus score and the pixel size are checked and a blurry or small photo gets a plain-words tip (you can still use it).

![Live camera preview on the photo step](docs/screenshots/22-camera-live-preview-1440.png)
*The photo step with the live preview. These screenshots use a browser's built-in fake camera test pattern, never a real room or person.*

![A still with the blur warning](docs/screenshots/23-camera-still-blur-warning-1440.png)

While reading or on the result screen, "Live camera" swaps the board photo for the live view (the numbered points stay on the photo). "Record" saves a video-only clip (no microphone is ever requested) into the session output folder, named with the attempt and check number (up to 200 MB), and lists it under the results. Recording stops by itself when the checks end, a new attempt starts, or the page is left.

![Live view while recording](docs/screenshots/24-camera-live-recording-1440.png)

Each camera problem has its own plain message and the file picker always works: no camera found, permission blocked, camera busy in another program, camera unplugged.

![Permission blocked](docs/screenshots/26-camera-blocked-1440.png)

Everything stays on `127.0.0.1`. The picture stays on this computer; in automatic mode only the still you choose is sent to the AI provider, as stated at consent. Recordings are never sent. The camera code sits behind one small source interface in `visual/guide.js` (`sources()`, `start(id)`, `takeStill()`), so another camera source can plug in later.

How it works:

1. A fixed safety screen comes first: unplug it and keep it unplugged, remove any battery, do not touch the big capacitor's legs. The first check is always a DC voltage reading across the big capacitor, and nothing else unlocks until it reads under 5 V. It is the only voltage reading in this version.
2. Take or choose a photo (a phone camera works). The original is kept unchanged and every marker is bound to its SHA-256; a new photo clears all markers.
3. Suggest checks: only after you press the consent button for that photo is it sent to the AI provider (only the photo, downscaled and without metadata, plus a fixed instruction). Or skip the AI and place the markers yourself. At most five checks: continuity, resistance or diode test.
4. Each suggestion also carries `part_marker`, the centre of the part it suspects (or `null` when the part cannot be seen); a guide file without that key is rejected. Our validator, not the model, decides what is shown. It drops any suggestion that needs power or mentions mains, and rejects bad coordinates, unknown units, missing fields and more than five checks.
5. You confirm each marker (Yes / Move it / Skip), read the meter and type the number, or press "Screen shows OL". The session engine records every reading with the source `TYPED_BY_USER`. Later, connected instruments can feed the same steps with the source `INSTRUMENT`.

Run the demo (a drawn, generic USB-C charger board and fixed suggestions; no network): `python guide_app.py --demo` from `software/`, then open http://127.0.0.1:8766. With `OPENAI_API_KEY` set, `python guide_app.py` uses the OpenAI adapter (model from `GUIDED_PROBE_OPENAI_MODEL`, default in `probe_guide.py`). Without a key, or with `--no-ai`, you place the markers by hand.

Honest limits:

- Suggestions can be wrong: wrong part, wrong spot, wrong expected range. In-circuit readings can differ from a part on its own. Check every marker yourself.
- Unplugged checks only. Never plug an opened charger in. Mains devices can hurt or kill; if in doubt, stop.
- This is a learning aid in development, not a qualified instrument, and the summary is not a diagnosis.
- The OpenAI adapter is tested offline against the documented request and response shape only; a live call has not been verified in this repository.

## What works today, and what does not

Works (from the repository's own records and the runs described here):

- The Python software runs a guided session in simulation: a step plan, a "why this test" text for every step, expected ranges, a simulated meter, stability checks and a measurement history written as JSONL.
- Photo import keeps the original bytes and binds probe markers to the image hash. Markers must be placed and verified by a person.
- Offline OBD-II style data decoding (`car-module/`), with no connection to any vehicle.
- Tests: **192 software tests ran in this release tree, 191 passed and 1 is skipped** (it needs a private case record that is not published). Run with Python 3.14.6.
- The seven stage-F development boards (controller, HMI, four-layer ADC, signal isolator, hardware latch, load, load monitor) have KiCad sources and recorded KiCad ERC/DRC results (`stage-F/native-checks/`). The stage-F notes report zero violations and zero unconnected items for them. Earlier stage boards are historical checkpoints and some still had open connections. KiCad was not re-run when this release was prepared, so treat those results as the project's records.
- The HMI firmware sketch has a recorded compile result (`stage-F/firmware-build/manifest.json`). The build outputs are not included.

Does not work or does not exist:

- No hardware has been fabricated, flashed, powered or tested. No physical testing has been done.
- The boards are development designs. They are not fabrication-ready: no Gerbers, no qualified parts list, no safety review.
- Firmware has never run on a board. It enables no measurement or energy-control output.
- Photo-based probe suggestions exist only as the experimental manual-mode guide above (suggestions confirmed by a person, readings typed by a person). Automatic reading of the meter and probe-contact checking are not implemented.
- The instrument adapters (for example the OpenOSC command adapter) have never been tested against a real instrument.

## Quick start

Requirements: Python 3 (tested with 3.14.6) and the Pillow package, which the photo code and its tests import. Everything else is the standard library. Nothing needs a network.

From the `software/` folder:

```
python -m unittest -v
python workstation.py --demo --output demo-measurements.jsonl
python visual_app.py --demo
python guide_app.py --demo
```

- The tests should end with `Ran 192 tests` and `OK (skipped=1)`.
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
3. Done (experimental, manual mode): read a board photo and propose up to five unplugged checks with red and black markers for a person to confirm, then guide typed readings to a plain-words summary.
4. Planned: read the same steps automatically from connected instruments (source `INSTRUMENT`), and check the probe contact.
5. Planned: tie photo evidence to the full step plan, with every AI suggestion kept outside the hardware safety limits.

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
