# Stage C engineering implementation and review

VERIFIED: revision B requirements remain the reference. No budget gate or specification reduction has been introduced. These are development sources, not a fabrication release. This stage does not complete the whole instrument.

## Implementation evidence

VERIFIED: three component-level schematic sources and placed PCB sources contain 93 components and 314 numbered pads. The controller has 20 components, the ADC/reference/buffer board 37 and the preliminary constant-current load 36. Connectivity, footprint numbering and component definitions are generated from boards.py. A structural S-expression check passes. This does not establish native KiCad compatibility or electrical correctness.

UNVERIFIED: native KiCad opening, ERC, DRC and final manufacturer land patterns. Routing is partial: controller 18/54 connection-tree edges, meter 24/79, load 29/77. A geometric local-routing pass is not a PCB design-rule check. Power planes, Kelvin routing, guard rings, return paths, creepage, antenna keepout, high-current terminals and heatsink attachment are incomplete. No Gerber, drill or assembly release was generated.

VERIFIED: parametric CAD generates 25 enclosure solids and three PCB envelope models. The enclosure is nominally 360 x 280 x 125 mm, split into four base and four lid sections for a nominal 220 mm printer bed. It includes removable trays, rails, joining bridges, a split thermal partition and replaceable blank panels. Eighty nominal geometry checks passed, including solid validity, bed envelope and selected interferences. The assembly STEP reimports as valid solids. Editable history remains in enclosure.py and design.json.

UNVERIFIED: print shrinkage, tolerances, screw retention, panel retention under force, creep, impact, assembly access, airflow and actual component fit. Reserved module envelopes are not measured components. The partition is not an electrical insulation rating. STEP files are marked REVIEW. STL and 3MF export code exists behind release flags; enclosure mesh files are withheld.

VERIFIED: 31 software tests and 11 engineering-source tests passed. The nine new communication tests cover malformed/truncated traffic, transaction bounds, command injection, binary blocks, read-only Modbus CRC framing, unknown identity quarantine and explicit link commissioning. The physical transport implements serial/TCP SCPI reading; no real instrument was connected. These are 42 software/source tests, not 42 hardware qualification tests.

UNVERIFIED: hardware communication, ADC firmware, physical self-test/calibration and the full AI diagnostic loop. Firmware remains a fail-closed console. No output can be enabled through the new read-only monitor. Clamp measurements, ESR, capacitance, ohms/diode excitation and switching have not been implemented by these boards.

## Calculation review

VERIFIED arithmetic with UNVERIFIED assumptions: ten series 1 Mohm resistors and a 100 kohm lower arm give 10.1 Mohm input resistance and 101:1 attenuation. A 30 V input becomes 0.29703 V. The allocated worst-direction high-range error sum is 12.1056 mV at 30 V against a draft 16 mV bound, over an assumed 10 C calibration excursion. This is not an accuracy specification. Missing gain/calibration uncertainty, leakage over temperature/humidity, resistor voltage coefficients, ageing and other ranges prevent qualification.

VERIFIED arithmetic: 450 V across 470 uF stores 47.5875 J. The divider alone would put 4.455 V on a node whose buffer/ADC use +/-2.5 V rails. The fault path is unsafe without the separate guard. Low resistor dissipation does not establish transient survival, safe interruption or personnel protection. The 450 V case remains an accidental fault evaluation, never an operating rating.

VERIFIED arithmetic with UNVERIFIED assumptions: two MOSFETs dissipating 50 W each, ambient 30 C, sink 0.20 C/W shared, interface 0.30 C/W per device and junction-case 0.23 C/W produce sink 50 C, case 65 C and junction 76.5 C. The 70 C case target requires a sink at most 0.25 C/W under these assumptions. Device DC SOA, current imbalance, insulating washers, airflow loss, thermal coupling, transient response and actual hotspot temperature are not qualified. A fan plus generic heatsink is not an accepted substitute for measured thermal resistance.

VERIFIED arithmetic with UNVERIFIED efficiency: a 150 W source at 90% efficiency dissipates 16.67 W and takes 4.63 A from 36 V. Input connector/cable loss, inrush, source derating and converter stability remain open.

BLOCKED numerical isolation qualification: working and fault common-mode voltages for each barrier, applicable insulation class, pollution degree, altitude, material CTI, impulse/withstand and leakage requirements must be established before assigning safe clearance or working-voltage ratings. USB shields, debug connections, external adapters and heatsink paths must be included. Neither an isolated-chip headline withstand voltage nor a plastic wall establishes system isolation.

## Load circuit limitations requiring redesign or proof

UNVERIFIED: nominal total command transfer is 20 A/V, with 0.25 V giving 5 A through two 0.1 ohm branches. The feedback return requires a qualified Kelvin layout and exact four-terminal shunt MPN. The placeholder shunt footprint and high-current input footprint cannot be manufactured as supplied.

VERIFIED arithmetic: the preliminary comparator threshold is 2.5 V x 10k/(84.5k+10k) = 0.26455 V, about 2.645 A per branch nominal. This does NOT establish the 5 A global cap or 100 W power cap. The comparator acts on the release transistor and is not latched. Threshold tolerance, comparator chatter, overtemperature detection, fan-failure response, hardware power limiting and independent fault latching remain missing. The external guard and safe disconnect are not present.

UNVERIFIED: the added default kill pullup uses the analog 12 V rail so loss of logic power is intended to inhibit gates. Bias injection is intended to keep disabled amplifiers from saturating high. Neither mechanism has been bench-proven; offset screening does not prove stability or single-fault safety. The 1 nF compensation values are placeholders pending simulation and measurement. No energization is authorized.

## Reference components and alternatives

VERIFIED: manufacturer pin-table references were checked for ADS1262IPW, OPA197IDBVR and TLV1702AIDGKR. The TLV1702 DGK VSSOP-8 package is used; SOIC-8 is not assumed available. Exact package drawings/land patterns still require native footprint review. reference-alternatives.csv records candidate interchangeability and required proof. Stock, authenticity, online marketplace availability and prices are UNVERIFIED.

Manufacturer references: [ADS1262](https://www.ti.com/lit/ds/symlink/ads1262.pdf), [OPA197](https://www.ti.com/product/OPA197), [TLV1702](https://www.ti.com/lit/ds/symlink/tlv1702.pdf), [ADR4525](https://www.analog.com/en/products/adr4525.html), [TNPW resistor family](https://www.vishay.com/docs/31006/tnpw.pdf), [IXTH30N60L2](https://www.littelfuse.com/products/power-semiconductors-control-ics/mosfets-si-sic/n-channel-linear/l2/ixth30n60l2), [ESP32-DevKitC](https://docs.espressif.com/projects/esp-dev-kits/en/latest/esp32/esp32-devkitc/user_guide.html). Device ratings are manufacturer data, not qualification of this instrument.

## Required continuation before release

BLOCKED fabrication release: complete the independent 450 V fault guard and isolated data/power circuits first; choose an applicable safety basis and exact parts. Complete relay break-before-make routing, energized-input inhibit, all meter ranges/excitation/ESR, source cutoff/reverse blocking, independent sensing, discharge contact/rebound validation and clamp interface. Complete the load power/thermal/latched protection and control-loop proof. Integrate qualified scope/generator modules without bridging isolation domains. Then finish routing and native ERC/DRC, review footprints against bought samples, calculate the complete uncertainty budget and execute physical single-fault, thermal and accuracy tests.

BLOCKED fabrication/print exports: relevant electrical/safety, thermal and physical-fit checks have not passed. There is no qualified 450 V protection design and no complete buildable workstation yet. Prices are not blockers. Missing charger photographs and verified test-point identity also prevent an actual guided charger diagnosis; no coordinates or fault diagnosis have been invented.
