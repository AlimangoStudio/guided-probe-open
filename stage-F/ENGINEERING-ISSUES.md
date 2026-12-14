# Engineering failure modes and regression evidence

## GP-001: nominal load thresholds exceed the current ceiling

VERIFIED root cause: 84.5k/10k from 2.5 V permits 5.291 A nominal across the two
0.1-ohm branches. The initial `test_branch_threshold_tolerance_budget_stays_below_five_amps`
failed at 5.291 A. Corrected R6 to 95.3k in the component source and native files;
the same test now checks both the original illustrative and larger total budgets.
This does not establish a qualified system current or power cutoff.

## GP-002: generic package geometry cannot accept selected power parts

VERIFIED root cause: the original load used a 2.54 mm header for an unresolved
power terminal, generic 10 mm-span shunt pads, and 1 mm TO-247 holes. Three native
geometry regressions failed before the replacement. Development geometry now uses
the selected terminal, proposed Ohmite lead form and larger MOSFET holes. Physical
fit, lead forming and thermal qualification remain UNVERIFIED.

## GP-003: native net-name synchronization must include copper and planes

VERIFIED root cause: native export adds '/' to sheet-local nets. Updating pads
alone leaves a pre-existing plane or trace on the old unprefixed net, causing
clearance/shorting errors despite an apparently matching name. The synchronizer now
updates tracks, vias and zones too. `test_native_net_sync.py` verifies all three
and preserves unrelated nets. Always refill zones after copper mutations before
relying on native DRC; saved fill polygons from before a route may be stale.

## GP-004: routing adjacent package pins independently can seal later escapes

VERIFIED observation: routing the monitor reference before adjacent comparator
inputs, and routing load amplifier supply/feedback before the command input, left
inaccessible input pads. Staggered all-pin escapes restored connectivity without
changing native rules. Current native-source hash regressions cover the resulting
boards. Routing does not qualify loop stability, noise or component bodies.

## GP-005: loop-amplifier bypass capacitors were too remote

VERIFIED geometry: positive-supply pads were about 19 mm from their 100 nF bypass
terminals. The draft 2.5 mm placement regression failed before the correction.
Capacitors now use direct approximately 2.19 mm supply connections and local ground
vias. Native connectivity and clearance are rechecked; analog behavior remains
UNVERIFIED until actual hardware measurement.

## GP-006: a moved bypass can cross an existing signal even when the pads fit

VERIFIED observation: a first local bypass candidate intersected the existing
amplifier-output route, and assuming rotation direction without reading native pad
coordinates produced a supply/ground crossing. Native DRC rejected both candidates.
The final horizontal placement has no such intersections. The clean-current-native
regression checks these reported shorts as well as the final placement distance.
Always inspect actual transformed pad coordinates and remove stale attachment
branches when moving parts; a schematic match alone does not validate geometry.
