# Stage C development files - NOT FOR FABRICATION

This is implementation progress, not completion of all requested workstation modules. The complete system's safety chain is not implemented by these three PCBs. No circuit, printed enclosure or physical instrument has been qualified. See ENGINEERING-STATUS.md for the explicit completion and release gates.

## Actual files delivered

- electronics/controller/: component schematic and placed 140 x 100 mm KiCad development PCB for an ESP32-DevKitC-32E carrier, interface connectors, pulldowns and LED/beeper driver. Guard/isolator connectors are their CONTROL-side interfaces; the carrier is not itself a safety isolator or output cutoff.
- electronics/meter_adc/: component schematic and placed 100 x 80 mm KiCad ADS1262 converter/reference/buffer development PCB. It accepts already isolated/regulated rails and post-guard signals. It is not a complete autoranging multimeter, excitation source, ESR stage or 450 V protection circuit.
- electronics/load_cc/: preliminary two-branch analog constant-current circuit, with 36 components on a placed 140 x 90 mm PCB. Loop compensation, safe operating area, global power/current limits and independent latched protection are incomplete. DO NOT energize this development circuit.
- electronics/connectivity.json and reference-parts.csv: actual numbered pins/nets and selected reference candidates. Generic passives/connectors and package/cathode orientation still need exact procurement footprint review.
- electronics/layout-checks.json: explicit partial local-routing counts. KiCad ERC/DRC has NOT been run; complete routing, reference planes, guard layout, antenna keepout, testability and footprint verification remain necessary.
- design.json: common nominal PCB/enclosure dimensions, board positions, design assumptions and locked fabrication-release flags.
- calculations.py/json: reproducible range/error allocation, source loss, load thermal and charged-capacitor arithmetic; unresolved isolation inputs listed without inventing clearance or certification.
- enclosure.py: editable, parametric CadQuery 2.8.0 source. mechanical/ contains individual review STEP solids, assembly STEP, SVG preview and geometry-check evidence. 25 enclosure parts, board trays, split rails and joining bridges; blank interchangeable panels. Eighty nominal geometry checks passed; physical fit is UNVERIFIED.
- MATERIALS.md: PC-ABS FR, PC FR, ABS and alternative material evaluation.
- software/transports.py in the parent software folder: real bounded SCPI serial/TCP transport, definite-block reader, read-only monitor and read-only Modbus framing. No device was physically connected.

## Rebuild

From project root, standard Python:

```
python stage-C/kicad_generate.py
python stage-C/verify_sources.py
python stage-C/calculations.py
python -m unittest discover -s software -v
python -m unittest discover -s stage-C -p test_design.py -v
```

CAD needs CadQuery 2.8.0 and its dependencies. The project-local environment is excluded from the downloadable archive; install the pinned tool on your own system or use the existing local environment:

```
.tooling/cad/Scripts/python.exe stage-C/enclosure.py
```

STEP preserves solid geometry, while the editable parameter history is in enclosure.py + design.json. No full parametric history is claimed for STEP. Dimensions of designed PCB outlines are exact nominal choices; power/guard/load component envelopes are RESERVED, not verified hardware dimensions.

## Remaining engineering work

Complete the independent fault guard, isolated power/data circuitry, relay/range/excitation/ESR circuits and supply/load circuits, then integrate the source and high-speed scope/generator hardware. Prove ADC/AFE error bounds over the actual environment, control-loop stability, MOSFET DC SOA, barriers, reference part/package correctness and heat management. Complete KiCad routing/ERC/DRC and physical dimension review. Only after the relevant checks may fabrication/print exports be released. Current component prices are not a blocker and no specifications were reduced.
