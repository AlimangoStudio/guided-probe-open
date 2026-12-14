# Guided Probe review entry point

Repository: `AlimangoStudio/guided-probe-open`.

This is an unfinished diagnostics-workstation development project. Source, native
checks and explicit status records are included so an AI assistant or a human engineer can
review what exists. Native ERC/DRC and software tests do not qualify physical safety,
accuracy, isolation, thermal behavior or a manufacturing release.

## Read in this order

1. [Current status and continuation](CHECKPOINT.md).
2. [Stage F board/evidence overview](stage-F/README.md).
3. [General-purpose generator/clamp recommendations](stage-F/GENERAL-PURPOSE-TARGETS.md).
4. [Hardware fault-latch circuit and integration](stage-F/HARDWARE-FAULT-LATCH.md).
5. [Load protection audit](stage-F/load-protection-audit.json).
   Read the [revised power layout](stage-F/LOAD-POWER-LAYOUT.md) and
   [independent analog monitor](stage-F/INDEPENDENT-LOAD-MONITOR.md) together.
6. [Controlled source requirements](stage-F/CONTROLLED-POWER-SOURCE.md) and
   [power/probe telemetry](stage-F/POWER-TELEMETRY.md).
7. [Owner requirements and draft numerical criteria](engineering_baseline.json).

## Current evidence

| Development board | ERC | DRC | Current result |
|---|---|---|---|
| Controller | Pass | Pass | Zero opens/parity errors |
| Two-encoder HMI | Pass | Pass | Zero opens/parity errors |
| Four-layer meter ADC | Pass | Pass | Zero opens/parity errors |
| Four-layer signal isolator | Pass | Pass | Zero opens/parity errors; domains remain separate |
| Hardware fault latch | Pass | Pass | Zero opens/parity errors; bench behavior unqualified |
| Revised load | Pass | Pass | Zero opens/parity errors; selected development power parts and Kelvin harness |
| Independent load monitor | Pass | Pass | Zero opens/parity errors; analog current/power trips remain unqualified |

Current native JSON/logs are under `stage-F/native-checks/`. Their input hashes must
match the corresponding editable board/schematic files. Ignored checks, including
missing courtyards, are retained in the reports; they were not hidden to obtain a pass.

The original two-layer ADC is retained as a comparison baseline with 12 opens.
Stage C/D/E reports and the root `SHA256SUMS.txt`/`verify_package.py` describe earlier
packages; use current Stage F evidence for present conclusions.

Current checks passed 203 Python tests (168 software and 35 Stage F), plus
17 camera lifecycle regressions, JavaScript selection and syntax checks. Twelve
synthetic browser acceptance flows passed; see [visual evidence](software/VISUAL-EVIDENCE.md)
and `stage-F/pr3-browser-review.json`. No physical camera was commissioned.
The full software run used the shared local
suite lock. Stage F tests cover routing, isolation separation, latch logic,
native/source agreement and rejection of incomplete load protection. See
`stage-F/publication-checks/summary.json` and its logs. All electrical and thermal
release flags remain false. Latest hardware work corrected the branch threshold,
power-part geometry, Kelvin separation and load routing; read the monitor's explicit
tolerance assumptions and missing validity supervision before drawing conclusions.

## Useful review questions

- Do the current schematics and native exports agree with the claimed status?
- Are return paths, reference/input filtering, component bodies and exact land patterns adequate?
- Does the proposed latch behave correctly through supply ramps, brownouts, stuck buttons and component faults?
- What must change to implement independent total-current, 100 W power, temperature and fan protection?
- How should the 450 V / 470 uF accidental-contact scenario be qualified without changing the 30 V normal meter limit?
- How should the new boards be integrated into the enclosure and isolated power/harness architecture?
- Which general-purpose generator and interchangeable clamp profiles should be commissioned?

## Source and reproduction

- `software/`: Python application, acquisition/control models and tests; Windows UI in `software/visual/`.
- `firmware/`: ESP32 source. HMI build manifests retain source hashes; compiled binaries are excluded.
- `stage-C/`, `stage-D/`, `stage-E/`, `stage-F/`: editable KiCad/CAD, calculations and staged evidence.
- `references/MartinD-MIT/`: reference material with its original license and provenance.
- `diagnostics/`: case structure and explicitly unverified observations; no invented board photos or probe points.

Run `python -m unittest discover -s software -v` and
`node software/visual/test_selection.cjs` for software checks. On the owner's PC,
full runs must use `<suite-lock.sh>` as recorded in the
checkpoint. KiCad-specific tests require its bundled Python; CAD tests require
CadQuery. These tools, caches, old ZIPs and local iterative backups are not in Git.

`python stage-F/verify_review.py` checks current local review evidence. The committed
review manifest covers the published review/source artifacts; publication exclusions
are intentional and must not be mistaken for missing commissioned hardware.


Car module: [offline implementation and boundaries](car-module/STAGE-0.md). Rebased onto merged PR3; no physical vehicle backend or authorization.
