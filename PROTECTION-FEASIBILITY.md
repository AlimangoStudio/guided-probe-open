# 450 V / 470 uF accidental-contact feasibility review

Status: UNVERIFIED engineering evaluation; fabrication BLOCKED. Normal operation remains <=30 V DC. No high-voltage measurement or discharge feature is added.

## Verified calculations

- Stored energy is 47.5875 J using 0.5 C V^2.
- A 1 Mohm supervisory input at 450 V initially conducts 0.45 mA and dissipates 0.2025 W total. At 30 V it dissipates 0.9 mW. These calculations do not establish a component pulse or working-voltage rating.
- With 470 uF and 1 Mohm, the RC time constant is 470 s. A high-impedance supervisory path detects a fault; it does not rapidly discharge the capacitor.
- A nominal 1 kohm discharge resistor would initially dissipate 202.5 W at 450 V, versus 0.9 W at 30 V. A circuit qualified only for low-voltage discharge must not accidentally connect this resistor to the fault capacitor.
- At 30 V the same 470 uF stores 0.2115 J. Qualifying at that energy does not qualify the 450 V fault case.

## Dominant engineering risks

UNVERIFIED: protecting the voltage divider is easier than protecting every low-impedance excitation path. Resistance, diode, ESR, Kelvin force, load and discharge paths can bypass a high-value series divider. Both HI and LO, both force leads and externally accessible source/load terminals need a fault analysis. LO is not necessarily safe just because it is labelled common. Clamp input must also be keyed and protected against a wrong connector; do not route mains into a 3.5 mm accessory jack.

UNVERIFIED: a relay's quoted AC voltage rating or dielectric withstand is not its DC breaking rating. A 450 V charged capacitor may arc during opening, and selector contacts can weld before software detects the event. A fast semiconductor guard must tolerate voltage, avalanche/linear stress, reverse connection, loss of supply and a failed-short device. Its resistance/capacitance affect meter accuracy and ESR. No unqualified relay board is selected here.

UNVERIFIED: a fuse must have a suitable DC voltage and interrupt rating; its clearing I^2t must coordinate with the clamp, traces and resistor network. A low-current 450 V fault through a large resistor may never clear a fuse. A high-current capacitor pulse may damage the clamp before a fuse clears. A TVS's advertised peak pulse power does not mean it can safely absorb 47.6 J at any pulse duration.

UNVERIFIED: semiconductor clamp currents must return to a dedicated fault-energy path rather than raise the ADC supply rail and propagate into controller/USB. Test loss of clamp ground, open resistor, shorted resistor, failed sense amplifier, unpowered instrument, connector flashover, contamination, moisture and repeated faults. Enclosure containment and operator-accessible conductor ratings matter even if the electronics survive.

## Proposed topology to evaluate

UNVERIFIED: a detachable, serviceable guard assembly ahead of every meter/force path, with energy-rated resistor strings in the permanent high-impedance supervisor, a dedicated fault detection/latch, normally-open suitably rated measurement selectors, and independently rated fast current limiting on low-impedance paths. Guard-to-meter isolation and replaceable sacrificial elements should stop damage propagation. This is a topology requirement, not a released component circuit. Avoid a claim of guaranteed instrument survival until every path and failure state is demonstrated.

BLOCKED: exact HV switch/relay/fuse/clamp part numbers, component voltage/energy margins, switching time, clearance/creepage, test category, enclosure requirements and fault-current envelope. Numerical creepage cannot be chosen only from 450 V: material group, pollution degree, altitude, impulse voltage, basic/reinforced insulation and the relevant standard/application need to be established.

## Cost boundary

UNVERIFIED: safety guard development and qualification are excluded from the earlier commodity-module allocation. Below-PHP-5,000 production cost remains unproven and is not an engineering gate. Continue designing the complete guard and investigate all six sourcing routes against its engineering requirements. Present costs transparently without lowering specifications. No purchase/fabrication authorization is granted; any specification deviation still requires explicit owner approval.

BLOCKED: the requirement to prevent injury, fire and propagation has not been demonstrated by calculations alone. No high-voltage fault experiment should be attempted from this document as a home-build instruction.
