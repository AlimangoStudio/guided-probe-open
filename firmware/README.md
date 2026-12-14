# ESP32 command console demonstrator

UNVERIFIED: Arduino sketch source supplied; no ESP32 compiler/toolchain or physical board has been used to validate it. It does not implement measurement or energy control. Do not connect it to power hardware.

It supports identity, version, capability/status/error queries, reset/abort/OFF requests and a self-test reply reporting uncommissioned hardware. All ON, setpoint, calibration, raw register and lease requests are rejected. It does not assert any GPIO. This is a starting communication console, not the final instrument firmware or independent hardware interlock.

The final design must use an audited parser/state machine (scpi-multimeter or equivalent after licence review), exact analog drivers, measured range settling, watchdog, emergency STOP wiring and commissioned limits. Protocol specification is ../PROTOCOL.md. Wi-Fi/Bluetooth are not implemented in this sketch.
