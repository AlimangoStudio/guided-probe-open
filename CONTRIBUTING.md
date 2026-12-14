# Contributing

Issues and pull requests are welcome, though this is an early development project.

- Keep claims honest. Use the labels VERIFIED (inspected source or recorded test), UNVERIFIED (proposal or untested) and BLOCKED (cannot proceed without something named). Do not claim physical testing, qualification or adoption without evidence.
- Add a regression test for every software fix. From `software/`, `python -m unittest -v` must pass.
- Do not contribute third-party schematics, manuals or files without a clear redistribution licence, and do not add secrets, personal data, device-owner photos or local paths.
- Safety changes (limits, interlocks, energy control) need a written rationale and a test. Do not add mains, energized or vehicle operation paths.
- By contributing you agree your software contribution is licensed MIT and your hardware design contribution CERN-OHL-P-2.0, as described in LICENSING.md.
