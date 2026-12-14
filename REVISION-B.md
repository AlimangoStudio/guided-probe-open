# Revision B - engineering standard before sourcing

VERIFIED owner direction incorporated: the PHP 10,000-15,000 figure is an optimization target, not a hard constraint. No design work is blocked by the current BOM cost. No specification reduction or procurement is authorized.

Delivered changes:

- REFERENCE-STANDARD.md/pdf/html: internal acceptance basis for 12 electrical instrument functions, with owner requirements, draft targets and OPEN details separated.
- REFERENCE-BOM.csv: 24 component groups and the characteristics required before exact parts can be frozen; unverified reference-grade cost allocations separated from the earlier commodity allocation.
- ALTERNATIVE-SOURCING.csv/html: 216 route assessments with candidate, specification, compatibility, cost basis, trade-offs, validation and evidence links. All six requested routes are covered for every module and component group. Unsuitable routes are explicitly rejected.
- engineering_baseline.json and deviations.json: machine-readable numeric screening baseline and empty approved-deviation register.
- software/qualification.py: documentary engineering screen independent of price. Passing never enables hardware or certifies an instrument. Nine new tests, 22 total passed.
- Previous engineering report, budget context and protection feasibility updated to remove cost-based engineering gates.

UNVERIFIED: new numerical accuracy/performance targets are proposed engineering criteria, not achieved measurements or silently approved scope changes. The six-route investigation is a first engineering sourcing screen, not a completed supplier quote, used-equipment inspection or recovery inventory audit. Final component MPNs, detailed guard schematic and physical validation remain engineering work.

Continue with part-level error/thermal/fault budgets against this standard, then select exact components and complete KiCad. Cost optimization follows conformance; safety and missing evidence remain legitimate release gates. No reduction in source power, load power, scope bandwidth or capacitor-fault scenario has been made.
