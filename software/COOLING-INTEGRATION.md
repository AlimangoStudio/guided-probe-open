# Temperature-controlled cooling — development only

Owner intent: quiet idle operation, automatic cooling and no dedicated physical fan switch. The electronic load is the principal heat source; assess the supply separately. Do not use the PC or ESP32 as the sole protection.

## Candidate implementation
- Heatsink-mounted temperature sensor (10k NTC candidate; select curve, tolerance, mounting and electrical isolation).
- Four-wire PWM fan with tach feedback (80 mm / 12 V candidate, not an approved part). Verify minimum running duty, startup boost, airflow through fins, dust restriction and enclosure exhaust.
- Independent analog temperature comparator and fail-safe sensor-validity, tach/airflow and power-validity supervision connected to the Stage F fault latch. Loss of supervision must inhibit energy. Preserve isolation domains. Fan power and cooldown must remain available after load shutdown; never automatically re-enable output.
- Pre-spin and prove cooling before admitting load power; idle fan-off only where thermal assessment permits. Fan tach alone cannot prove airflow. Manual full-speed request may increase cooling only, never override a trip.
- Windows: show measured heatsink temperature, age/validity, commanded duty, measured RPM, cooling state and latched fault separately. Until real telemetry exists, show unavailable, never synthetic readings as hardware. Manual full-speed control must remain disabled until a commissioned transport exists.
- Reference software policy is non-energizing and does not supply a safety permit. Hardware must independently trip even if software freezes.

## Provisional policy
Below 40 C idle off, 40–44.9 C 35%, 45–54.9 C 65%, 55 C and above 100%, 70 C and above inhibit and latch in hardware. Cooldown off threshold 37 C. Pre-spin may run even below 40 C. These are simulation defaults, not validated thermal limits. Determine actual trip point from worst-case junction-to-sink resistance, sensor error/lag, device SOA, ambient, derating and fault energy.

## Release gates
Validate heatsink and fan with thermal calculations and controlled bench tests: worst-case ambient and dissipation, hot restart, fan stall, blocked airflow, disconnected/shorted sensor, supply brownout, MCU/PC loss, post-shutdown cooldown, independent trip latency and manual reset. Do not authorize fabrication or energized operation from this PR. Add physical schematic, firmware drivers, telemetry integration and enclosure airflow design before qualification.
