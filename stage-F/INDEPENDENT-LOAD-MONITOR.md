# Independent analog load monitor development

VERIFIED: `electronics/load_monitor/` contains a component-level schematic and PCB
candidate, with no application MCU or software in its measurement/trip path.
Current native results are in `native-checks/load_monitor/summary.json`; those
results establish only the connectivity/rules actually checked.

Two INA826AID differential amplifiers measure the two 0.1-ohm branch shunts through
separate Kelvin pairs. Equal 40.2-kohm averaging resistors and an OPA197 gain of two
produce approximately 1.78027 V per amp of total current. Another OPA197 buffers
a four-resistor voltage divider, producing one quarter of the load input voltage.
An AD633ARZ multiplies those signals; its output is approximately 0.0445068 V/W.
A third OPA197 produces the 3.9 V power threshold from the external 2.5 V reference.
The TLV1702 compares measured power and divided total-current signals to their
thresholds. Its two open-collector outputs share `OC_FAULT_N` with the fault latch.

VERIFIED arithmetic: nominal static trips are 87.63 W and 4.494 A. With the explicit
allocations in `load-monitor-audit.json`, conservative latest static trips are
98.24 W and 4.671 A. This intentionally leaves margin below the 100 W / 5 A ceilings;
it does not promise operation at exactly 100 W or 5 A. The load's MOSFET/heatsink
design must still withstand the full specified dissipation and transient energy.

The multiplier's full-temperature error allocation is **0.3 V**, corresponding to
3% of its 10 V full scale, rather than 3% of the measured power. The calculation
includes current-amplifier input/output offsets and gain drift, resistor and shunt
budgets, divider error, comparator offset and reference/gain error. Uniform bounds
use both V <= 30 V and total I <= 5 A, including unequal positive branch currents.
These are conditional calculations, not a statistical simulation or hardware result.

## Integration required before operation

| Connector/pin | Function | Required connection |
|---|---|---|
| J1/1, J1/2 | Branch A Kelvin +/- | Actual branch A shunt sense terminals |
| J1/3, J1/4 | Branch B Kelvin +/- | Actual branch B shunt sense terminals |
| J1/5, J1/6 | Load voltage / return | Protected load input voltage and power-domain return |
| J2/1, J2/2, J2/3 | +15 V, -15 V, return | Qualified monitored isolated analog rails |
| J2/4 | 2.5 V reference | Qualified, monitored power-domain reference |
| J2/5 | Active-low fault | Fault latch J1/3 and revised load J3/3 |

VERIFIED source integration: the revised load now provides J4 with the matching
six-pin order and separate Kelvin nets, plus selected development shunt/terminal
geometry. BLOCKED: physical lead forming, harness assembly and qualification remain.
The monitor is not commissioned by the existence of these connectors and this
table. Its 30 V inputs are not accidental-contact protection. Do not connect them
to arbitrary DUT points or the normal meter input.

BLOCKED: The independent safety loop must remain open unless both analog rails,
reference, input connections, temperature and fan are proven valid. This prototype
does not yet generate those validity signals. Unpowered comparators do not provide
safe fault indication by themselves. Startup, reference failure, missing negative
rail, wire faults and brownout need separate fail-safe circuitry and bench tests.
Both +/-15 V rails are power-domain rails and must not bridge the meter/controller
isolation boundary. Isolation is a system property, not established by this board.

UNVERIFIED: Exact shunts must satisfy the allocated 2% total resistance budget,
including self-heating, temperature, mounting and aging. Resistors and reference
have 0.2% total budgets; the generated 0.1% labels specify initial tolerance only.
AD633A temperature range is -40..85 C. Exact assembly, supply regulation, ground
errors, noise/hysteresis, cutoff latency and overload energy remain unqualified.
The nominal transfer calculation is not an NGspice/SPICE or component-fault model.

## Source and checks

- `load_monitor_source.py`: component pins/values and editable-source generator.
- `audit_load_monitor.py`: source-derived nominal transfer and interval arithmetic.
- `test_load_monitor.py`: over-power versus over-current distinction, unequal
  branches, domain checks, SOIC pin mapping and native netlist/value agreement.
- `finish_load_monitor.py`, `escape_load_monitor.py`, `route_adc_signals.py`:
  recorded layout operations; current native files, not rerunning these over an
  existing board, are the authoritative saved layout.

The SOIC AD633ARZ and PDIP AD633AN use different pin mappings. This board uses the
SOIC mapping. Manufacturer references checked December 8, 2026:
[AD633 Rev K](https://www.analog.com/media/en/technical-documentation/data-sheets/AD633.pdf),
[INA826 Rev G](https://www.ti.com/lit/ds/symlink/ina826.pdf),
[OPA197 Rev C](https://www.ti.com/lit/ds/symlink/opa197.pdf), and
[TLV1702](https://www.ti.com/lit/ds/symlink/tlv1702.pdf).

Fabrication release, qualified 100 W cutoff and energized-operation authorization
remain false. No board has been built or commissioned by these calculations.
