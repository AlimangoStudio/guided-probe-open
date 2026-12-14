# Proposed command protocol v0.1

Owner dual-mode change: stage-E/HMI-PROTOCOL.md adds the implemented host/panel state protocol and records the encoder/OLED prototype's limitations. It does not grant a measurement/energy lease or relax any limits below.

UNVERIFIED specification. Only the explicitly listed subset in firmware/README.md is implemented. Not certified SCPI compliance or full OpenOSC compatibility.

Transport: isolated USB serial first (115200 8N1 candidate), BLE framed UTF-8 and authenticated Wi-Fi later. Newline-terminated ASCII commands, maximum 192 bytes; no command chaining in the prototype. Queries end with `?`. Standard abbreviations may be added only via an explicit tested table. SI units, finite numbers only. One authenticated control lease, multiple observers only if read-only. Never expose a raw register-write backdoor.

## Discovery and measurement

| Command | Meaning |
|---|---|
| `*IDN?` | Manufacturer, model, unique serial, firmware |
| `SYST:VERS?` | Protocol version |
| `SYST:CAP?` | JSON capabilities plus commissioned limits; missing capabilities are disabled |
| `SYST:ERR?` | FIFO error with code and plain message |
| `*TST?` | Self-test; never energize external terminals without explicit admission |
| `*RST` | Abort, all outputs open, invalidate lease; do not erase calibration |
| `ABOR` | Immediate de-energize, discard pending acquisition |
| `SYST:LEASE <nonce>` | Acquire ownership only in safe idle state |
| `SYST:HEART <nonce>,<seq>` | Fresh monotonically increasing lease heartbeat; stale/duplicate never refresh |
| `CONF:VOLT:DC <range>` | Configure protected voltage path, supply/load off |
| `CONF:RES <range>` / `CONF:CONT` / `CONF:DIOD` / `CONF:CAP <range>` | Admit only discharged target; hardware gates still apply |
| `CONF:ESR` / `CONF:LOWR` / `CONF:CLAMP` | Select supported primitive; immutable compliance/current ceilings |
| `SENS:RANG:AUTO ON|OFF` | Firmware allowed low-level range changes within the selected function |
| `INIT` / `FETC?` / `READ?` | Trigger / latest / fresh acquisition; never return stale data as fresh |

Extended `FETC?`/`READ?` record: `{seq,t_monotonic_us,function,value,unit,range,status,contact,source_current,compliance,cal_id,uncertainty}`. Status includes OK, OVERLOAD, EXTERNAL_VOLTAGE, CONTACT_UNKNOWN, UNSTABLE, SATURATED, STALE, CAL_INVALID, HARD_FAULT. Invalid values must be null plus reason, not numeric zero. OpenOSC adapter uses its actual DMM command profile rather than assuming this extension exists.

## Supply, load and discharge

| Command | Meaning |
|---|---|
| `SOUR:VOLT <V>` / `SOUR:CURR <A>` | Stage setpoints with output off; limits 30 V/5 A/150 W, checked after calibration as well as before |
| `OUTP ON|OFF` | ON requires commissioned hardware, healthy lease and sensor/interlock state; OFF always accepted |
| `MEAS:POW:VOLT?` / `MEAS:POW:CURR?` | Independent output monitor, not programmed setpoints |
| `LOAD:CURR <A>` / `LOAD ON|OFF` | CC load subject to 100 W, SOA, temperature, voltage and current ceilings |
| `DISCH:START` / `DISCH:STAT?` | Low-voltage discharge admission; return residual value/uncertainty and rebound state |
| `CAL:BEGIN <fixture_id>` / `CAL:POINT ...` / `CAL:COMMIT <crc>` | Guided known-standard calibration; cannot raise safety ceilings |

State machine: SAFE_IDLE -> LEASED_IDLE -> VERIFIED_ROUTING -> MEASURE or SOURCE or LOAD or DISCHARGE. Any fault -> LATCHED_FAULT -> SAFE_IDLE only after explicit clear with healthy hardware. All function changes break connection, verify open, check residual voltage and only then make the next path. Specific relay timing, heartbeat timeout and discharge completion threshold must be measured and commissioned; proposed 500 ms lease maximum is not a proven emergency-stop time. Hardware STOP bypasses every parser and queue.

Firmware handles actuator timing, acquisition, calibration, mode interlocks and safety. PC handles board identity, test choice, expected values, stability policy, diagnosis and repair workflow. New diagnoses using existing primitives need no firmware change. New physical functions or safety fixes can require a firmware update; do not promise literally never reflashing.

## Car module: offline Stage 0 only

The car module is a separate proposed ESP32 unit. Its current `CarOfflineTransport`
is in-process only and cannot open serial, Bluetooth, CAN or network interfaces.
The original `CAR:STAT?`, `CAR:LIST`, `CAR:TIER`, `CAR:OBD`, `CAR:DTC?` and `CAR:VBAT?`
names remain draft future firmware commands, not commands implemented by the
electrical workstation or safe to forward through its existing transport.

The fake endpoint uses bounded UTF-8 JSON objects with exact fields
`{epoch,seq,command,args}` and replies `{epoch,seq,result}`. The connection epoch
changes on reconnect; request IDs must strictly increase. Commands are `STAT`,
`LEASE`, `HEARTBEAT` (nonce/sequence), `TIER` (0/1), `LIST` (boolean enabled),
`OBD` (service/PID/freeze-frame fields) and `VBAT`. Unknown commands/fields, raw CAN
injection and the nonexistent write tier are refused. Physical-switch and bus-state
fixture setters are outside this PC command parser. The module model, rather than
the PC adapter alone, enforces the DRAFT read-service profile.

The fake ECU emits synthetic continuation frames without real flow control. No
vehicle CAN address or FC transmit path is supplied. Complete normative framing,
timing, firmware enforcement and hardware silence require a separate audit and
bench stage. Read `car-module/STAGE-0.md` and `car-module/AUDIT-NOTES.md` before
extending this profile. OBSERVED/SIMULATED car data never grants a hardware permit
or asserts a failed part. No vehicle connection is authorized by this protocol.
