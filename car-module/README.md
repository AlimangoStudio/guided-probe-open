# Guided Probe car module (unit 3): analysis and build specification

Status: OFFLINE STAGE 0 SOURCE ADDED, 2026-12-08. Read [STAGE-0.md](STAGE-0.md)
and [AUDIT-NOTES.md](AUDIT-NOTES.md). The hardware/firmware specification below remains
a proposal. No physical module is built or qualified; fabrication, vehicle connection
and purchase are not authorised. All release flags stay false.

Written as an analysis and build specification; an audit follows before any vehicle is connected.

Labels: VERIFIED = read on the cited source or in this repository. UNVERIFIED = believed, not checked against the
primary source. BLOCKED = cannot proceed without something named. DRAFT = a number that needs engineering review.

## 0. Owner direction, 2026-12-08: general first

"just do general first. general honda, toyoto, mitsubishi, ford, isuzu, nissan."

So the first target is the general (legislated) diagnostic data that every make shares, proven on these six makes. The
Honda ABS job in section 1 is no longer the first job; it stays BLOCKED and waits until the general reader works.

What "general" means here: the engine and transmission data and fault codes that the OBD-II / EOBD rules require every
compliant car to answer in the same way, whatever the brand. One reader, one decoder, six makes. Brand-specific systems
(ABS, airbag, body, immobiliser, and each maker's own extended data) are a later tier per make.

What must be found out per car, by test, not assumed (all UNVERIFIED until a real car answers):

| Question | Why it matters |
|---|---|
| Does this car answer general requests at all? | A diagnostic plug does not prove OBD-II support. Cars built for markets without an OBD rule at the time, and many older Asian-market petrol and diesel models, have the plug but answer only the maker's own protocol. |
| Which bus: CAN, or the older single-wire K-line? | Roughly, cars from the late 2000s on use CAN on plug pins 6 and 14; older ones use K-line on pin 7 or a maker bus. The Philippine fleet has many older cars, so K-line decides how many cars the tool can read. |
| Which general data does it support? | Each car reports its own list of supported parameters. Diesels (common here: pickups and SUVs) report a different set from petrol cars. The software must ask the car for its list and never assume one. |
| Bit rate and address size on CAN | Two legislated bit rates and two address sizes exist. Detected passively and from the first reply, never guessed. |

Make notes to check, not facts (UNVERIFIED, from general knowledge, each needs a real car):
- Honda, Toyota, Mitsubishi, Nissan, Isuzu: older models have maker-specific diagnostic plugs or protocols and may not
  answer general requests; newer CAN models normally do for the engine.
- Ford: general data on the usual CAN pins; Ford also runs a second, slower CAN bus on other plug pins for body systems.
  Version 1 connects only pins 6 and 14 and ignores that second bus.
- Isuzu and other diesel pickups: expect a shorter supported-parameter list.

Design consequences of "general first":
1. Stage 3 is no longer one car. It is a coverage table: one row per car tested (make, model, year, fuel, market), with
   bus found, bit rate, address size, supported-parameter list, codes read, and agreement with an ordinary scan tool.
   The table lives in `car-module/coverage/` and is filled only from real captures.
2. The board gets a K-line transceiver footprint from the first revision (DRAFT), even though K-line firmware comes
   after CAN, so older cars do not need a second board. K-line needs its own tier rules: its start-up sequence is itself
   a transmission, so it is never done in tier 0.
3. The decoder is data-driven and brand-neutral. Brand-specific decoding is a separate data file per make, added later,
   and never mixed into the general tables.
4. Target for calling the general reader done (DRAFT, owner to confirm): at least one car from each of the six makes
   read and compared against an ordinary scan tool, including at least one diesel and one car older than 2008.

## 1. Honda ABS: the finding that keeps it out of the general stage

**Plain OBD-II will not read the Honda ABS fault codes.** The owner's first real job is the Honda HR-V ABS module.
Legislated OBD-II (SAE J1979 over ISO 15765-4) covers the emission-related computers only: engine and transmission.
Honda's ABS/VSA unit speaks a Honda-specific diagnostic protocol.

- VERIFIED: SAE publishes J2809, "Honda Diagnostic Serial Data Link Protocol - ABS/VSA System", described as the
  proprietary diagnostic protocol for the ABS or VSA ECU on some Honda vehicles, and states it does not apply to all
  Honda vehicles. Source: https://www.sae.org/standards/content/j2809_201710/
- BLOCKED: the content of J2809 has not been read (it is a paid document). Whether it applies to the owner's HR-V, which
  bus and addressing it uses, and which requests read fault codes are all unknown. No address or service number for the
  Honda ABS appears in this specification on purpose. Do not take one from memory or from a forum post.
- BLOCKED: the HR-V model year, market and engine are not recorded. See the owner questions in section 11.

Consequence: the module is built in stages. General data on the six makes first (section 0), Honda ABS only when a
protocol source exists.

## 2. What the owner asked for (VERIFIED from the owner's own statements, 2026-12-03 to 2026-12-08)

- A third unit after the electrical unit and the eyes: "OBD over Bluetooth for cars", all logic in the same PC software;
  the user chooses car mode or the general tester and the software adapts.
- "The car module is his own ESP32 CAN board, read first, write (code reset) later."
- Build order: "i will build the diagnostic first, then the eyes, then the car codes". Asking for this specification now
  does not change that order unless the owner says so.
- Parts must be buyable by anyone (PCB fabrication service board plus commonly sold modules): "if i can source it, anyone can build it".
- The reference he pointed at: a public video titled "Claude hacked a 1994 Jeep's engine computer with a $3 Arduino".

## 3. The reference project, and how this module differs

- UNVERIFIED (press coverage only; the video was not watched and the project's own repository was not located): a 1994
  Jeep Cherokee, which predates OBD-II, was read through its six-pin diagnostic port over Chrysler's SCI serial bus with
  an Arduino Nano on three wires; AI agents read live engine data, copied the computer's program and, in one agent's
  case, ran their own code inside the engine computer. The coverage says the project is public under GPL-3.0.
  Coverage: https://www.techeblog.com/claude-reverse-engineer-old-jeep/ and
  https://pasqualepillitteri.it/en/news/32499/claude-code-codex-1994-jeep-engine-computer
- This module does NOT do what that project did to the engine computer. Version 1 never writes to a vehicle computer:
  no code injection, no memory writes, no programming, no code clearing, no actuator tests.
- Different car generation: the Jeep used a pre-OBD-II single-wire serial bus. The owner's HR-V bus is still unknown without its exact year/market and documentation. The idea carried
  over is only this: a cheap microcontroller on the diagnostic port, with the AI reading the data directly.
- Licence: GPL projects (that one, python-OBD and similar) are reference reading only. No code is copied into this
  repository, which has no licence file yet.

## 4. Scope

In scope for version 1:
- Read the legislated OBD-II data of a CAN-bus car: live data, stored, pending and permanent fault codes, freeze frame,
  vehicle information.
- Passive listening to the diagnostic CAN bus (no transmission at all) with capture to file.
- Battery voltage at the diagnostic connector.
- The same guided workflow as the electrical unit: every step carries `why_this_test`; AI and manual modes; skipped steps
  never pass by assumption; readings keep their provenance and time.

Out of scope for version 1 (refused in firmware, see section 6):
- Clearing codes, actuator tests, adaptations, coding, programming, security access, any memory write.
- Honda ABS/VSA diagnostics (BLOCKED, section 1).
- K-line firmware (ISO 9141-2, ISO 14230) in the first firmware release; the footprint is on the board (section 0) and
  the firmware follows CAN. J1850 and maker-specific pre-OBD plugs are out.
- CAN FD cars. VERIFIED: the ESP32 controller "is not compatible with ISO11898-1 FD Format frames, and will interpret
  such frames as errors" (Espressif TWAI documentation, link in section 5). On a CAN FD bus the module must stay passive
  or stay off; it must never transmit there.
- Use while driving. Version 1 is for a parked car: ignition on, engine off, or idling in a ventilated place with the
  parking brake set.

## 5. Hardware

The car module is its own small board, separate from the Stage F workstation boards. It has no electrical connection to
the workstation: the only link to the PC is Bluetooth. That keeps the laptop and the workstation's measurement ground
away from an intentional wired car data-ground connection. This does not qualify
automotive power protection, service USB, charging or accidental connections.

| Block | Requirement | Label |
|---|---|---|
| Controller | ESP32-WROOM-32 (the same family already chosen for the controller and HMI). Its CAN controller is called TWAI. | VERIFIED: "compatible with ISO11898-1 Classical frames ... Standard Frame Format (11-bit ID) and Extended Frame Format (29-bit ID)" |
| CAN transceiver | External, ISO 11898-2, 3.3 V logic, must loop TX back to RX. Candidate family named by Espressif: SN65HVD23x. | VERIFIED requirement ("The TWAI controller does not contain a integrated transceiver"); exact part is DRAFT |
| Bus termination | None fitted. The car already has its termination; a diagnostic tool must not add 120 ohm. | UNVERIFIED (standard practice; confirm against ISO 15765-4) |
| Connector | SAE J1962 male plug on a short cable. Pins used: 4 chassis ground, 5 signal ground, 6 CAN high, 14 CAN low, 16 battery positive. No other pin is connected. | UNVERIFIED (pin numbers as widely published; confirm against J1962 before layout) |
| Power input | From pin 16, which is live even with the ignition off. Required: a fuse at the plug end (DRAFT 500 mA), reverse-polarity protection, a transient suppressor rated for automotive load dump, then a buck converter to 3.3 V rated for at least 36 V input (DRAFT). | DRAFT: values need a protection calculation like `PROTECTION-FEASIBILITY.md` |
| Battery voltage sense | Divider from the protected rail to an ESP32 ADC input, DRAFT range 0 to 20 V, DRAFT accuracy 2 percent. Reported as its own reading, never mixed with OBD data. | DRAFT |
| Bus protection | Common-mode choke and low-capacitance ESD diodes on CAN high and low. | DRAFT |
| Indicators | One power LED, one bus-activity LED, one LED that is on only while the module is allowed to transmit. | DRAFT |
| Physical switch | A slide switch "LISTEN ONLY / ASK". In LISTEN ONLY the transceiver's transmit input is held recessive by hardware, so no firmware fault can transmit. | DRAFT: this is the independent safety layer for tier 0 |
| Sleep | The module must draw under DRAFT 5 mA when the bus has been silent for DRAFT 5 minutes, so it cannot drain a parked car's battery. | DRAFT |
| Link | Bluetooth to the PC. USB on the module is for flashing only, with the car unplugged; the board must not be powered from the car and connected to the laptop by USB at the same time unless an isolator is added. | Owner preference (Bluetooth) plus DRAFT rule |

Espressif source for the TWAI statements:
https://docs.espressif.com/projects/esp-idf/en/v5.0.9/esp32/api-reference/peripherals/twai.html

Parts follow the repository rule: nothing is selected on price alone, the bill of materials is provisional until the
audit, and safety parts (fuse, suppressor) need documented ratings from a traceable source.

## 6. Access tiers, enforced in firmware and hardware

The PC software, the AI and the technician can all ask for anything. The module decides what leaves the plug.

| Tier | What it may do | How it is enforced |
|---|---|---|
| 0 Passive listen | No frames, acknowledgements or error frames may reach the bus. | Hardware switch must independently hold TX recessive. Software Listen Only Mode alone is insufficient: Espressif documents dominant-error-bit errata and an IDF workaround (GP-CAR-001). Physical silence remains UNVERIFIED until bench capture. |
| 1 Read requests | Send only requests on a fixed allow-list of read services, to the legislated OBD-II addresses. | Allow-list compiled into the firmware; anything else is refused before it reaches the CAN driver and is logged |
| 2 Write | Clear codes, actuator tests, anything that changes the car. | Not present in version 1 firmware at all. A later version needs its own specification, an owner decision and a separate audit |

Important: tier 1 transmits. Listen Only Mode cannot be used for it, so tier 1 depends on the allow-list being correct.
The allow-list is therefore tested exhaustively (section 9).

Tier 1 allow-list, DRAFT, to be confirmed by the implementing engineer against the text of SAE J1979 and ISO 15765-4 before coding:
- Service 01 current data, 02 freeze frame, 03 stored codes, 06 on-board monitoring results, 07 pending codes,
  09 vehicle information, 0A permanent codes.
- Refused: 04 (clears codes and monitor status), 08 (controls an on-board system), and every service above 0A, which
  includes the manufacturer-specific and UDS services (session control, security access, write data, routine control,
  input/output control, download and upload).
- Requests go to the legislated functional address only in version 1. Physical addressing of a single computer is a
  later step.
- Rate limit: DRAFT at most 10 requests per second, one request at a time, no retries faster than the standard's timing.

## 7. Firmware

- Fail closed: power-up state is tier 0. Tier 1 needs the physical switch in ASK, a fresh lease from the PC (reuse the
  `SYST:LEASE` and `SYST:HEART` idea in `PROTOCOL.md`) and a successful passive bit-rate detection. Losing the lease or
  the Bluetooth link returns the module to tier 0 at once.
- Bit-rate detection is passive: listen at 500 kbit/s then 250 kbit/s (the two legislated rates, UNVERIFIED until
  checked against ISO 15765-4) and pick the one that receives valid frames. Never probe by transmitting. If the bus is
  silent, report "no traffic" and stay in tier 0; the technician turns the ignition on.
- If the controller reports rising error counters or bus-off, stop transmitting, return to tier 0 and report it. Never
  auto-recover into tier 1.
- ISO 15765-2 transport (multi-frame messages, flow control) is implemented on the module, with the standard's timing.
- Every received frame and every sent request gets a sequence number and a monotonic timestamp, as the electrical unit
  does for readings.
- No car identifiers are logged by default: the vehicle identification number is shown to the technician and stored only
  when the technician saves the case.

Proposed commands, in the style of `PROTOCOL.md` (UNVERIFIED specification, to be finalised by the implementing engineer):

| Command | Meaning |
|---|---|
| `CAR:STAT?` | Tier, switch position, bit rate found, error counters, battery voltage, frames seen |
| `CAR:LIST ON|OFF` | Start or stop passive capture (tier 0) |
| `CAR:TIER 0|1` | Ask for a tier; 1 is refused unless every condition above holds; 2 does not exist |
| `CAR:OBD <service>,<pid>` | One allow-listed read request; the reply is the raw bytes plus the decoded value |
| `CAR:DTC? STORED|PENDING|PERM` | Fault codes by kind |
| `CAR:VBAT?` | Battery voltage at the plug, with its uncertainty |

## 8. PC software

- A new transport beside the existing ones in `software/transports.py`, and a car adapter following the offline
  fake-adapter pattern already used for the power telemetry tests.
- Decoding of services, parameters and fault codes lives on the PC, in data files, not in firmware, so new parameters
  need no reflash. Each decoded value keeps the raw bytes it came from.
- The session engine treats car steps like any other step: `why_this_test` is mandatory, a skipped step never passes,
  and the AI proposes while the technician proceeds, skips, retests or overrides.
- A fault code is an observation, not a diagnosis. The software must not name a failed part from a code alone; it plans
  the next test (for example a wheel-speed sensor resistance check with the electrical unit).
- AI link: the car module needs no special AI interface. It reaches the AI through the same session engine and request
  path as the meter and the power source. A direct tool interface for an AI agent is a separate decision for the whole
  workstation, not part of this module.

## 9. Stages and the tests that prove each one

| Stage | Needs | Proves | Evidence the implementing engineer must produce |
|---|---|---|---|
| 0 Offline | No hardware, no car | Transport framing, allow-list, tier logic, decoding, session integration | Unit tests with a fake engine computer: every service number 00 to FF requested, only the allow-list passes; multi-frame replies; lost link drops to tier 0; silent bus stays tier 0; bus-off drops to tier 0; a regression test for each refusal that fails without the guard |
| 1 Bench | The board plus a second CAN node on the bench (no car) | Electrical design, passive mode truly silent, bit-rate detection, sleep current | Native ERC and DRC as for Stage F; a logic-analyser or second-node capture showing zero transmitted bits in tier 0, including no acknowledge bit; measured sleep current |
| 2 Car, passive | A parked car, switch in LISTEN ONLY | Reads real traffic without disturbing the car | Capture file; no warning light, no stored communication code afterwards (checked with an ordinary scan tool) |
| 3 Cars, general data | Switch in ASK, ignition on, engine off first; one car at a time from Honda, Toyota, Mitsubishi, Ford, Isuzu, Nissan | Live data and fault codes match an ordinary scan tool on each make | One coverage-table row per car (section 0) with a side-by-side record against a commercial reader: supported-parameter list, stored codes, battery voltage. A car that does not answer is recorded as such, not skipped |
| 3b Older cars | K-line firmware and its tier rules | Reads a pre-CAN car | Same coverage row, plus a capture of the start-up sequence |
| 4 Honda ABS | A protocol source (section 1) and its own specification | Reads ABS codes | BLOCKED |

Stages 2 and 3 need the audit the owner asked for and his explicit go-ahead before the plug goes into a car.

## 10. Safety and limits

- A diagnostic tool on a car's bus can interfere with the car. Tier 0 hardware silence and the allow-list exist for that
  reason; neither is optional.
- Pin 16 is unfused from the module's point of view and can deliver very high current. The fuse must be at the plug end
  of the cable, before any wiring that could short.
- The module is not a certified automotive product. It carries no claim of compliance with automotive EMC or safety
  standards. It is a development tool for a parked car.
- Emissions law: version 1 cannot clear codes or reset monitors, so it cannot be used to hide a fault before an
  inspection. A later write tier must keep the record of what was cleared and when.
- Hybrid and electric vehicles: the module touches only the diagnostic connector. It gives no protection or guidance for
  high-voltage systems.

## 11. Questions for the owner (they do not hold up Stage 0)

1. Which cars can you reach for testing, per make (model, year, petrol or diesel)? The coverage table needs real cars.
   For the later ABS job: which HR-V exactly (year, market, engine).
2. Is the ABS job a warning light with a stored code, or a module that does not answer at all? A dead module is an
   electrical-unit job (power, ground, bus voltage at its connector), not a code-reading job.
3. Buy SAE J2809 (a paid standard) for the ABS stage, or first try reading what an ordinary Honda-capable scan tool sends
   by passive capture? Passive capture is cheaper and stays in tier 0.
4. Is a commercial scan tool available to compare against in Stage 3?
5. Does this specification move the car module ahead of the eyes unit, or does the build order stay as it was?

## 12. Changes for the implementing engineer to apply in the main tree (not made in this pull request)

These were the original handoff integration requests. Current offline changes are described in STAGE-0.md:
- `ENGINEERING-REPORT.md` says "eyes and OBD modules remain out of scope". Update the sentence to point here once the
  owner confirms the order.
- `engineering_baseline.json`: add a module entry for the car module with the DRAFT numbers above, each marked DRAFT.
- `PROTOCOL.md`: add the `CAR:` commands after review.
- `REVIEW-START-HERE.md` and the Stage F review manifest: list this folder when it holds evidence.
- A repository licence, before any third-party code or data file is added for decoding.
