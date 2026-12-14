# Validation record - 2026-12-07

VERIFIED latest dual-mode/learning change: 78 distinct tests passed (60 software, 11 Stage C, 5 Stage D, 2 HMI artifact checks). The software suite used the shared suite lock. Final display/learning adjustments were checked with targeted tests; a second consolidated rerun was deferred while another job held the lock. Actual logs and the distinction are in stage-E/test-results/. The 23-component HMI schematic passes native ERC and schematic/PCB parity; its PCB still fails DRC with 34 open connections. Encoder/OLED firmware is uncompiled and physically UNVERIFIED. Electrical and thermal release gates remain locked.

VERIFIED latest Stage D: 60 distinct tests passed: 44 software tests (fresh rerun through the owner's shared suite lock), 11 retained Stage C source tests and 5 Stage D artifact tests. The nine targeted session/UI tests also passed after adding image revalidation at start and before record creation. Native KiCad 10.0.8 ERC passed for four schematics. DRC FAILED for all four boards: controller 2, meter 12, load 48, isolator 28 unconnected items. Native reports and exact input hashes are in stage-D/native-checks/. No electrical fabrication or energized operation approved.

VERIFIED latest Stage D: 25 fit-only enclosure parts exported as STL and 3MF, plus a separate warning tag. Mesh hashes, triangle structure and separate unpowered authorization checked. Headless Chrome rendered the local interface's completed synthetic sequence; screenshot in stage-D/visual-interface.png. No actual charger photos or instrument traffic used. Earlier records below describe prior stages and are superseded where the latest record differs.

VERIFIED stage C: 31 software tests and 11 engineering-source tests passed, after regenerating all three development boards. Custom structural parsing found 93 component instances and matching placed footprints. Native KiCad ERC/DRC has NOT run. These checks do not qualify the circuits or approve manufacture.

VERIFIED nominal CAD only: 80 geometry checks passed for 25 enclosure parts and three PCB envelopes. Review STEP assembly reimported as valid solids. Actual hardware fit, print tolerances, flame resistance, thermal performance and system isolation remain UNVERIFIED. STL/3MF and fabrication exports are withheld by locked release flags. See stage-C/ENGINEERING-STATUS.md for incomplete circuits and required safety work.

VERIFIED: `python -m unittest -v` in software/ passed 13 targeted tests in 0.017 s. Tests cover energized/stale/wrong-target residual rejection, isolation and excitation qualification, unknown probe points, nonfinite input, fresh-reading dwell, out-of-order data, invalid contact/status/units, instability, OpenOSC command selection/parsing, original-image hash/dimensions, synthetic record labelling and mismatched evidence rejection.

VERIFIED revision B: `python -m unittest -v` passed 22 targeted tests in 0.032 s. Nine added checks cover the engineering-screen policy, expensive conforming and cheap underpowered candidates, capacity versus safe operating limits, missing/unverified evidence, invalid units/nonfinite/boolean values, unresolved generator requirements, per-active-channel sample rates, complete six-route sourcing coverage and absence of approved deviations. These tests validate software behavior, not any instrument's advertised or physical performance.

VERIFIED: deterministic simulation produces a stable 21.0018 V synthetic reading and JSONL record with SIMULATED status and no diagnosis. This is not a charger reading.

VERIFIED: PDF generated as eight pages; overview contact sheet and diagram reviewed visually. Text/tables fit page regions at overview scale. Human review of engineering substance still required.

VERIFIED: ten upstream repository revisions and full nontruncated Git file-tree metadata retrieved through the connected GitHub tool. Schematic/board/PDF paths and licence-file paths recorded. These facts do not mean source safety, accuracy or all licences were validated.

VERIFIED: original MartinD MIT reference licence, two schematic files and two board files downloaded from the pinned revision; EAGLE XML parses and source SHA-256 recorded. A limited component-level inspection is recorded in references/MartinD-MIT/SOURCE-REVIEW.md. No source changes made.

UNVERIFIED: OpenOSC adapter on physical hardware; ESP32 compilation/flash; KiCad opening/ERC; analog circuits; PCB layout; protection; accuracy; thermal performance; all safety limits and compliance; AI perception/diagnosis. No commercial/physical device connected in this work.

BLOCKED: all physical prototype proof gates in ENGINEERING-REPORT.md. No firmware/compiler or KiCad executable was found in the checked PATH/standard Program Files location. No fabrication files released.
