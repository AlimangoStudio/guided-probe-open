# Car module audit and implementation boundary

## GP-CAR-001: software listen-only does not prove silence

VERIFIED: Espressif documents ESP32-family TWAI errata where dominant error bits
can be sent in listen-only mode, plus an IDF workaround forcing error-passive state.
Hardware TX gating and independent bench capture remain mandatory. Exact silicon,
IDF configuration and gate circuitry remain UNVERIFIED.
[Espressif documentation](https://docs.espressif.com/projects/esp-idf/en/v5.1/esp32/api-reference/kconfig.html#config-twai-errata-fix-listen-only-dominant).

## GP-CAR-002: multi-frame replies require transport-control addressing

Application read services and ISO-TP flow control are distinct operations. The
functional-only request rule does not define the complete FC return path. Stage 0
receives synthetic frames and emits no CAN frame. GP-CAR-008 now models an FC
permission as a counter/event before admitting the fake ECU's remaining frames.
That does not demonstrate an active VIN transaction. Firmware needs a narrowly
admitted FC context for an existing response, with confirmed per-responder
addressing/timing, rather than arbitrary PC CAN frames.
[Public ISO-TP transport reference](https://origin.kernel.org/doc/html/v6.12/networking/iso15765-2.html).
Normative ISO 15765-2/-4 text has not been reviewed here; production transport and
conformance remain BLOCKED.

## GP-CAR-003: support refresh must revoke stale capabilities

VERIFIED regression: accumulating support bitmaps kept a removed PID queryable.
The regression failed before the fix. Base-zero refresh now replaces that ECU's
cached support; later refreshes revoke their own range and all descendant blocks.
Refresh invalidation happens before dispatch, including silent responders and
failed refreshes (GP-CAR-010). Requests require advertised
support, and replies retain their individual source identity.

## GP-CAR-004: identifier consent must be checked before requesting

VERIFIED regression: checking consent only while recording allowed one fake VIN
request before rejecting a non-boolean consent. The test failed with one dispatch
and now passes with zero. Vehicle-information values/raw bytes are redacted from
history/journal unless consent is exactly true. Module audit events omit response
bodies. Future passive raw capture needs its own identifier/privacy policy.

## GP-CAR-006: a refusal from the car is an answer, not a link fault

VERIFIED regression (review of PR 2 head bd1a159): a reply of `7F <service> <reason>`
was treated as an uncorrelated frame, so one unsupported request dropped the read tier
and the decoder raised. Seven new tests failed before the fix. An exact three-byte
refusal that echoes the request service is now a correlated reply: it is returned as a
`NEGATIVE_RESPONSE` observation with the raw reason byte, the tier stays admitted, and a
refusal from a responder that never advertised the parameter no longer closes the link.
A refusal for another service, or of any other length, still disarms. A refused or
malformed support refresh revokes that responder's cached block (fail closed, as in
GP-CAR-003). Reason `78` (response pending) is held, at most three per responder, until
that responder's final reply; pending with no final reply is incomplete and disarms,
the same as no reply. No reason-name table is carried: names need a citable source.
VERIFIED model boundary: advancing-clock tests admit a final reply before the
0.5 s lease expires and disarm at the deadline; response pending never renews the
lease. This is synchronous fixture behavior, not a real-time watchdog or normative
pending-response timeout qualification.

## GP-CAR-007: support discovery must gate every PID-carrying request

VERIFIED regression: only service 01 data parameters were gated. Later bitmap blocks
(`20`, `40` ...) and every service 02, 06 and 09 request went out with no support
reported. Seven new tests failed before the fix. Support is now cached per service (and
per freeze-frame number) and per responder. Only parameter `00` of a scope may be asked
unprompted; a later block needs its own bit set in the previous block; a positive reply
from a responder that did not advertise the parameter closes the link, as before for
service 01. Freeze-frame replies must echo the requested frame number or the read
disarms. DRAFT, UNVERIFIED against the normative text: services 02, 06 and 09 are
assumed to use the same four-byte support bitmap as service 01, and the freeze-frame
number is assumed to follow the PID in the reply. Three existing tests changed with the
stricter rules: the default fixture gained a `09 00` support reply, the vehicle-identifier
test discovers support first, and the service 02 dispatch fixture echoes its frame number.

## GP-CAR-008: the model hid the flow-control gap of GP-CAR-002

VERIFIED regression: the fake ECU sent the rest of a long reply unprompted, so the VIN
read passed offline although a real responder waits for flow control. Five new tests
failed before the fix. The fake module now counts and logs one modelled flow control per
accepted first frame, to that responder only, inside an admitted read; with it turned
off (`flow_control=False`) a long reply never completes and the read disarms, which is
what the earlier model would have met on a car. Short replies, refusals and refused
requests send none. This is a counter and an event in a simulation. Real addressing,
block size, separation time and timing remain BLOCKED exactly as GP-CAR-002 states.

The default remains `flow_control=True` for this strictly synthetic constructor:
it models the intended successful long-reply path and emits no frame. The explicit
false-path regression must disarm immediately. This default is not a future
firmware setting or permission for any physical backend.

## GP-CAR-009: another ECU masked an incomplete long reply

VERIFIED regression against PR4 head `8390737`: with flow control disabled, a
first ECU's pending assembly expired while a second ECU's short refusal was read.
The transaction then returned success and retained tier 1. The new advancing-clock
regression failed before the fix. Withholding modelled flow control now raises a
transport fault immediately and disarms the whole read, clearing partial data and
the busy flag. No other responder can mask the incomplete transfer.

## GP-CAR-010: support refresh retained unreachable or silent capabilities

VERIFIED regressions against `8390737`: refreshing block 20 without its continuation
bit left a previously discovered PID 41 authorized; a silent ECU also retained
support after a different ECU answered the refresh. Both regressions failed before
the fix (the silent case dispatched a request before failing). Refresh now revokes
the selected block and all descendants for every cached responder before dispatch.
Each valid response grants its own newly reported bits only. Further blocks require
discovery again. Denied queries cause no dispatch.

## PR4 source review and protocol limits

VERIFIED: the three fixture updates were inspected: service 09 discovers support
before VIN; the default fixture advertises that support; service 02 echoes its
requested freeze-frame number. Five additional review tests cover GP-CAR-009,
both GP-CAR-010 paths and lease expiry/before-expiry behavior. The before-fix run
is retained in `evidence/pr4-before-fix.log`; final results and source hashes are
in `evidence/verification.json`.

The public [Linux ISO-TP transport reference](https://origin.kernel.org/doc/html/v6.12/networking/iso15765-2.html)
confirms the first-frame/flow-control/consecutive-frame relationship. The
[ELM manufacturer manual](https://www.elmelectronics.com/wp-content/uploads/2016/07/ELM327DSH.pdf)
describes multiline VIN replies and flow-control configuration. Neither source
qualifies this model's complete services 02/06/09 bitmap/frame layout or pending
timeout profile. Those remain DRAFT/UNVERIFIED against the normative text. No
third-party implementation or normative table was copied. Raw reason bytes are
retained without a reason-name table. Production protocol conformance remains BLOCKED.

## Remaining boundaries

GP-CAR-005 VERIFIED regression: closing a stale fake transport initially disconnected
the new connection epoch. The test failed before the fix. Close now affects the
module only while the caller still owns its epoch; an old client cannot revoke
the new link. This is connection bookkeeping, not physical bus qualification.

- Stage 0 is a Python gateway/firmware-policy model, not ESP32 firmware. No physical
  backend, Bluetooth driver, CAN transmitter, K-line initializer or vehicle address
  table exists. Switch/bus flags come from a trusted simulation fixture API only.
- The seven read services form a DRAFT profile; exhaustive tests prove that model's
  policy, not automotive standards conformance. Hardware silence remains untested.
- Three numeric PIDs are decoded. Full freeze-frame/monitor/VIN variants and mode-03
  wire/count parsing remain open. `dtc_words` decodes already-extracted synthetic
  two-byte words only. There is no fault-description database or failed-part inference.
- Limited factual examples were checked against
  [OBD Solutions](https://www.obdsol.com/knowledgebase/obd-software-development/reading-real-time-data/),
  [Senquip](https://cdn.senquip.com/wp-content/uploads/2024/08/13083857/APN0035-Rev-1.0-Reading-OBD-from-a-Light-Vehicle.pdf)
  and [ELM manufacturer documentation](https://www.elmelectronics.com/wp-content/uploads/2016/07/ELM327DSH.pdf).
  No third-party implementation/DBC was copied. These examples do not replace the
  normative standards. A repository licence remains an owner decision before any
  third-party code/data is added.
- Bluetooth avoids an intentional PC data-ground wire; it does not qualify vehicle
  power protection, service USB, charging or accidental connections.
- Honda ABS, real six-make coverage, K-line, hardware power protection and vehicle
  connection remain unimplemented/unqualified. All release flags remain false.
