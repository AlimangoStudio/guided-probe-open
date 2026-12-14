# Load power-board continuation

VERIFIED: The revised load and independent analog monitor both have current,
source-hashed native ERC/DRC passes, with zero opens and schematic-parity errors.
This resolves the previous 52-open layout checkpoint. It does not commission the
100 W load or release manufacturing.

## Corrected source and geometry

- R6 is now 95.3 kohm, rather than 84.5 kohm. The nominal sum of the two branch
  thresholds is 4.748 A. The original illustrative tolerance model gives 4.921 A;
  the larger total allocations (0.2% resistors/reference, 2% shunts) give 4.985 A.
  These conditional calculations exclude board ground error and response time.
- J1 uses a development footprint for **Wurth 691137710002**: 5.00 mm horizontal
  pitch, 1.30 mm finished holes. The old 2.54 mm header could not accept that part.
- R11/R12 select **Ohmite 13FPR100E**, 0.1 ohm, 1%, four-terminal, 3 W at 25 C
  free air. Maximum body dimensions are approximately 16.3 x 5.48 mm. A proposed
  horizontal lead form uses 25.4 mm axial pad span and 3.18 mm paired-lead pitch,
  with 1.2 mm finished holes. Lead forming and body stand-off require actual fit
  checks; this is not an Ohmite recommended PCB land pattern.
- Each IXTH30N60L2 TO-247 hole is now 1.8 mm, preserving the 5.45 mm pin pitch.
  The old 1 mm holes were smaller than the documented maximum lead width.
- Shunt sense pins now have distinct `SENSE_A_P/N` and `SENSE_B_P/N` PCB nets.
  Joining sense pads to power pads with PCB copper would defeat the intended
  four-terminal connection; the connections occur inside the actual resistor.
- J4 adds the six-wire monitor harness. Pins 1..4 are Kelvin A+/A-/B+/B-; pin 5
  is load input voltage and pin 6 power-domain return. It maps to monitor J1 in
  that order. The two fault outputs must also connect to the existing latch bus.

## Routing evidence and limits

B.Cu carries the explicit 4 mm input/drain trunk and 3 mm branch source paths.
Signal routing uses F.Cu/In2.Cu; In1.Cu and a B.Cu return pour use POWER_0. Gate
clamp and gate-source-resistor spurs are low-current connections to the source PTH
pads. Those spurs and the voltage-sense branch are not alternative power paths.
The signal router refuses to repair a missing power connection with 0.2 mm copper.
Regression tests check the preserved power widths and the separate sense nodes.

The two loop-amplifier 100 nF positive-rail bypass capacitors now connect about
2.19 mm from the supply pads, with local ground vias. Their previous distance was
approximately 19 mm; the draft 2.5 mm placement regression failed before the move.
Placement and connectivity do not establish the complete AC return-loop behavior.

UNVERIFIED: Copper thickness, annular/thermal behavior, return-plane bottlenecks,
actual component bodies and harness ratings still need manufacturing review and
physical qualification. Native DRC does not establish ampacity. The new shunt value
is not a claim of a 5 A continuous single-branch rating: at 2.5 A it dissipates
0.625 W; at 5 A it dissipates 2.5 W before tolerance. Its 3 W nameplate derates
linearly above 25 C to zero at 200 C, so a single-branch fault cannot be justified
using the 25 C rating alone. Actual self-heating/TCR and loop behavior are unmeasured.

BLOCKED: The monitor prototype adds separate total-current/power trips but requires
validity supervision for its +/-15 V supplies, reference and sense leads. Thermal,
fan, reverse/backfeed, source/disconnect, SOA/transient and compensation work remain.
The original nominal 100 W / 5 A ceilings have not been raised. Read
[independent-monitor notes](INDEPENDENT-LOAD-MONITOR.md) before integration.

## Reproduction and references

`rebuild_load_power_layout.py` backs up the old candidate, generates the selected
development geometry and explicit power paths, and discards generic local traces.
`prepare_native_board.py` synchronizes pads, tracks and zones to native net names.
`fanout_load_control.py`, `refine_load_bypass.py` and `route_adc_signals.py` complete signal connections;
native reports and the committed board are authoritative. The initial placement
SVG inside the board directory is not a current routed-copper preview; use
`previews/load_cc_DEVELOPMENT_REVIEW.svg`.

Manufacturer material checked December 8, 2026:
[Wurth terminal drawing](https://www.we-online.com/components/products/datasheet/691137710002.pdf),
[Ohmite four-terminal dimensions and derating, page 2](https://dpk3n3gg92jwt.cloudfront.net/domains/ohmite/pdf/res_10.pdf),
[Littelfuse IXTH30N60L2](https://www.littelfuse.com/products/power-semiconductors-control-ics/mosfets-si-sic/n-channel-linear/l2/ixth30n60l2).

No components were purchased, assembled or energized during this continuation.
`LOAD-DEVELOPMENT-BOM.csv` lists native-value-matched reference parts for the load
and monitor. Exact passive MPNs, physical qualification and procurement remain open;
the root BOM describes the earlier package and is not the final current parts order.
