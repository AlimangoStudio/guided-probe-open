# Stage 0: offline implementation

VERIFIED SOURCE: `software/car_offline.py` implements an in-process fake module
with connection epochs, monotonic IDs, bounded JSON, replay refusal, a short draft
lease and a fixed read-service policy. It refuses writes and raw CAN injection.
Switch/bus flags are internal fixtures, not fields the PC command parser accepts.
There is no physical transport or controller firmware in this stage.
Lease checks run on commands and response processing; no real-time watchdog task
or physical lease-expiry timing is demonstrated by this synchronous model.

`car_isotp.py` reassembles bounded synthetic Classical frames per source, checking
length, sequence, timeout and wrap. It generates no acknowledgement or flow control.
`car_decode.py` preserves raw bytes/provenance and decodes support bitmaps plus
coolant temperature, engine speed and vehicle speed from a small original table.
Unknown data stays raw. The separate DTC-word helper does not parse all wire-level
DTC variants or identify failed components. Read [audit notes](AUDIT-NOTES.md).

Refusals (`7F`) are observations, not link faults (GP-CAR-006). Every PID-carrying
request in services 01, 02, 06 and 09 needs support that the fixture reported
(GP-CAR-007). One modelled flow control is counted per long reply (GP-CAR-008); it
is not a transmitted frame.

PR4 review adds immediate failure when flow control is withheld, pre-dispatch
support refresh invalidation for silent responders and descendant blocks, and
advancing-clock pending-response lease checks. The fake model defaults its FC
counter on; this is not a physical transport permission. Services 02/06/09 layouts
and production timing remain draft/unqualified. See GP-CAR-009/010 in the audit.

`car_session.py` reuses the existing learning validator and `Sequence` through an
observation-specific subclass. Results are OBSERVED/SIMULATED, never a diagnostic
pass. Skip makes no reading; retest/previous/manual override invalidate dependants.
Journal navigation events retain those invalidations on replay. Vehicle-information
values/raw bytes are redacted unless consent is explicitly true. Plug voltage is
a separately labelled fake ADC value, not an OBD measurement.

## Reproduce without a car

```
python -m unittest discover -s software -p test_car_stage0.py -v
python software/car_demo.py --output .tooling/car-stage0-new-run
```

Full software runs on the owner's PC require the shared suite lock; targeted files
do not. The demo refuses to overwrite an earlier journal. No real VIN, capture or
port is required. `evidence/stage0-demo/` is explicitly simulated. Vehicle coverage
contains no data rows until real audited comparisons occur.

Tests cover every service byte 00..FF, all seven admitted services, rejection before
dispatch, tier/lease/link/error guards, replay, malformed frames, multi-frame
separation/wrap/timeout, discovery, privacy and shared navigation. Actual counts and
hashes are in `evidence/verification.json`. These tests do not validate firmware,
bit-rate detection, bus timing, transceiver silence or automotive power protection.

Next: audit normative addressing/FC rules, implement and compile the ESP32 policy
and drivers, design the protected board/TX gate, then conduct the no-car bench stage.
Vehicle stages still require the requested audit and explicit owner authorization.
