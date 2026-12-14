# Power-domain hardware fault latch - development circuit

VERIFIED: `electronics/fault_latch/` contains a component-level circuit, routed PCB,
project-local libraries and native netlist. Its current native ERC/DRC reports have
zero violations, opens and schematic-parity errors. This establishes native
connectivity only; fabrication and energized operation remain withheld.

## Circuit behavior

Two CD4093BE Schmitt NAND packages implement a cross-coupled fault latch, a
power-up inhibit, physical edge-reset conditioning and reset qualification.
The [TI CD4093B datasheet](https://www.ti.com/lit/ds/symlink/cd4093b.pdf)
defines the numbered NAND gates and supply range used in this circuit.

An asserted fault sets FAULT_Q. Q1 then clamps the load release-transistor base
through CLAMP_RELEASE. A physical reset pulse is accepted only when the fault
set input is clear and LOAD_ALLOW is off. Reset cannot take priority over an
active fault in the ideal gate model. The reset button is AC-coupled, so holding
it does not provide a continuous DC reset request. Startup RC inhibition lasts
longer than the nominal reset-edge pulse; actual ramps and timing are unqualified.

The independent normally-closed loop uses a local pull-down so an open loop
sets a fault. Loop feed is current limited. The comparator input is a separate
open-collector fault line, with a local pull-up; it is not tied directly to the
release-transistor base. The [TLV1702 datasheet](https://www.ti.com/lit/ds/symlink/tlv1702.pdf)
permits open-collector pull-up independent of comparator supply voltage within
its specified limits. Behavior during supply loss still needs physical testing.

## Required load-board revision and harness

| Latch J1 pin | Latch net | Revised load J3 pin / net |
|---|---|---|
| 1 | POWER_P12 | 1 / POWER_P12 |
| 2 | POWER_0 | 2 / POWER_0 |
| 3 | OC_FAULT_N | 3 / OC_FAULT_N |
| 4 | LOAD_ALLOW | 4 / LOAD_ALLOW |
| 5 | CLAMP_RELEASE | 5 / RELEASE_BASE |

The new load schematic moves U3 outputs 1 and 7 from RELEASE_BASE to OC_FAULT_N.
It passes native ERC with zero parity errors, but its PCB is incomplete with 52
opens. The latch cannot be attached to the old Stage D load circuit: its comparator
and transistor-base nets differ. Generic headers remain dimensional placeholders;
keyed connectors and harness verification are required before assembly.

J2 is the independent safety-loop connection. J3 is the physical momentary reset
switch. Temperature, fan health, rail validity, STOP/guard supervision and all other
required fault sources must be implemented in that loop. It is not a jumper-to-enable
feature, a substitute for the source/input guard, or a completed safety system.

## Verified checks and limitations

Five source/netlist regressions check the feedback wiring, fault-dominant reset,
request-off interlock, reset AC coupling and agreement between generated native
schematics and reviewed component connections. They do not simulate component
faults, propagation delay, temperature leakage, contact bounce or supply brownout.

`load-protection-audit.json` records the remaining load problem: the existing
branch-current thresholds imply approximately 5.291 A total nominal trip, and
about 158.73 W at 30 V. With the explicitly stated illustrative tolerances and the
comparator's published full-temperature offset, the example reaches about 5.470 A.
Reference and shunt tolerances in that example are assumptions, not selected-part
guarantees. Adding a latch does not establish the 5 A / 100 W operating envelope.

BLOCKED: qualified total-current and power limiting, exact shunt/connector packages,
MOSFET SOA, loop compensation, temperature/fan/rail monitors, fault cutoff, mounting
and physical fault/thermal qualification. The new 100 x 80 mm latch board and the
110 x 90 mm isolator also need enclosure integration; earlier trays do not prove fit.
