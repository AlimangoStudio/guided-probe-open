# Runnable PC foundation

Standard-library Python 3.11+; no installation needed. From this folder:

```
python -m unittest -v
python workstation.py --demo --output demo-measurements.jsonl
```

Implemented: instrument interface; simulator; voltage-only OpenOSC command adapter with an injected transport; verified-point preflight; fresh-reading stability/dwell checks; JSONL records; hash-bound original PNG overlays. No real instrument is automatically discovered or opened. No energizing instrument control is enabled. Commercial VISA/USB/BLE adapters, AI retrieval, board parsing and automatic meter reading remain unimplemented.

The OpenOSC adapter has not been tested against an instrument. Its reads carry CONTACT_UNKNOWN and cannot be automatically accepted as stable contact-valid measurements. This is deliberate: a constant open-lead reading is not proof of correct probe contact. `isolation_qualified` and other commissioning properties must come from trusted instrument configuration, never directly from AI output.

The 50 mV residual admission policy is a demonstration setting, not a qualified discharge threshold or substitute for hardware protection. The demo uses synthetic data and synthetic coordinates only. No measurement is attributed to the MECHANIC charger. Existing records in its case folder are owner-reported observations.

SVG generation embeds exact original PNG bytes and leaves the source untouched. The importer rejects JPEG until orientation and dimensions have been validated by an import pipeline. Coordinates must be placed on the original oriented pixel grid; a title is escaped and no arbitrary file path/URL is inserted into the SVG. The code does not yet provide a full photo security/metadata pipeline.

No third-party repository implementation is copied into this foundation. Before integrating upstream projects, pin the revision and review all relevant file and dependency licences.

## Engineering screening (revision B)

qualification.py compares candidate metric evidence with engineering_baseline.json using exact units and finite numeric values. It distinguishes rated capacity from the system's permitted operating ceiling. Its result is only documentary screening; it never enables outputs, certifies hardware, approves a deviation or authorizes spending. Price is recorded but cannot cause an engineering rejection. Tests cover expensive conforming and cheap underpowered candidates, missing evidence, unknown generator requirements and scope sample rates per active channel.

CLI: `python qualification.py M04 candidate.json`. Candidate metrics use `{value,unit,verification,source}` records. Only VERIFIED evidence with a source is screened; the caller must establish its provenance independently. No claim is made that accepting a JSON label verifies evidence. The full reference-standard qualification plan remains mandatory.

## Photo to probe guide (experimental, manual mode)

`probe_guide.py` (validator, providers, guided session), `guide_app.py` (local page), `visual/guide.html` and `visual/guide.js`, `demo_board.py` (drawn generic charger board), `guide_fixtures/` (demo answers and an example in the documented OpenAI response shape; the example is not a recorded live call). Tests: `test_probe_guide.py`, `node visual/test_guide.cjs`.

Typed readings use `Session.begin_typed` / `submit_typed_reading`: the same steps, `validate_step`, hash-bound overlays, `Sequence` progression and `record_measurement` record shape, with `source: TYPED_BY_USER` and contact `USER_REPORTED`. Instrument admission (`admit`, `ControlAuthority`) is not used on this path because the PC commands no instrument; only unpowered continuity, resistance, diode and the fixed capacitor-voltage check are allowed. Instrument records now carry `source: INSTRUMENT`. A typed reading can never be recorded as an instrument reading.

The guide runs as its own local page (`guide_app.py`, default port 8766) and leaves `visual_app.py` and `visual/index.html` unchanged, so the source hashes in `stage-F/pr3-browser-review.json` stay valid.
