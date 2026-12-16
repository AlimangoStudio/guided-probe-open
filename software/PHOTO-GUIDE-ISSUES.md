# Photo guide regression records

Each failure below was reproduced by a regression in `test_probe_guide_safety.py` (or `visual/test_guide.cjs`) on ea6c1c4 before the correction. The tests use a drawn board and fixture answers only. They show these gates hold for those synthetic cases; they do not show the tool is safe on a real board. Run `python -m unittest test_probe_guide_safety -v` from `software/`.

| Permanent ID | Root cause and correction | Regression |
|---|---|---|
| GP-GUIDE-001 | The stored-charge (capacitor) Yes checked only that both markers existed, so red and black on one spot were accepted and a 0 V reading of that spot unlocked every check. The shared pair check now runs on that Yes, on AI proposals and before every attempt. | identical capacitor markers are refused and nothing starts |
| GP-GUIDE-002 | The same-spot rule for ordinary checks used the 0-1 view box (0.005), so points 12-24 px apart on a 4000 px photo passed. Pairs are now measured in pixels of the stored photo: at least 1% of the diagonal, never under 12 px. | close capacitor / check markers on a large photo are refused |
| GP-GUIDE-003 | "This board has no big capacitor" removed the stored-charge step and the prerequisite on every other check: a self-reported absence unlocked everything. Check 1 now always exists; the claim only moves its points to the wall input. | no-capacitor claim still needs the stored-charge reading first |
| GP-GUIDE-004 | A Yes was not bound to the photo or the marker coordinates, and begin / do the checks again did not re-check them, so changed or restored state was reused. Each Yes now stores photo SHA-256 + coordinates, and one gate runs before every attempt. | changed markers or photo after confirmation block begin and do the checks again |
| GP-GUIDE-005 | Check 1 text said the reading "proves" the board "is safe to touch" and "You can go on". The text now says only what was measured and where, and that it does not prove the board is safe. A test scans every user-visible string for clearance words. | no clearance words in source text or a whole demo run |
| GP-GUIDE-006 | Check 1 accepted a unit override: "300" with mV passed as 0.3 V while the 600 V range showed 300 V. Check 1 now accepts volts only. | millivolt override cannot shrink a high reading |
| GP-GUIDE-007 | A direct "retype" request for a later check moved the screen to that check before check 1 passed. Retype and skip of later checks now need a passing check 1 in this attempt. | locked check cannot be brought up by type again |
| GP-GUIDE-008 | The saved-guide mode confirmed every marker and started for any photo, not only the photo the guide was made for. It now does so only when the photo SHA-256 matches; any other photo stays at marker confirmation. | saved guide for another photo does not start by itself |
| GP-GUIDE-009 | Provider text (if_pass, labels) could carry clearance words to the result banner. Such suggestions are now dropped. | provider text claiming clearance is dropped |
| GP-GUIDE-010 | Demo output was not labelled: records said UNVERIFIED_PHYSICAL. Demo sessions are now fixed as SIMULATED in the page, API, summary, both JSONL files and recording names. | demo outputs say simulated everywhere; restart keeps the demo simulated |
| GP-GUIDE-011 | A device input marked unknown or powered did not stop the readings. Anything but "unplugged" now stays at marker confirmation. | unknown device input stays at marker confirmation |

Hardening without a separate reproduced failure: `Sequence.available` treats any recorded result as a met prerequisite, and the guide relied on retyping a failed check 1 inside the same lock. The guide now also refuses readings, retype and skip of later checks unless check 1 passed in this attempt.
