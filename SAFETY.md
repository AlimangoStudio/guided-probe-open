# Safety boundary

Guided Probe is an unfinished development project.

- **Not a qualified instrument.** Nothing in this repository is a calibrated or certified measuring instrument, and no procedure here is a validated repair procedure.
- **Hardware is development-only.** The KiCad boards and enclosure CAD are not fabrication-qualified. Do not order, build or rely on them as a safety-rated device.
- **No mains connection.** Publication authorises no connection to mains and no probing of mains-powered circuits. Work on mains equipment needs a qualified person and proper isolation, independent of this project.
- **No energized operation.** The supplied firmware and software enable no energy-control output. The 450 V / 470 uF figure in the documents is a fault-evaluation case, not an operating rating.
- **No vehicle operation.** The car module decodes recorded or simulated data offline. It has no physical vehicle backend and does not authorise connecting to a vehicle.
- **Simulation is not evidence.** The demo uses synthetic data. Simulated results say nothing about physical behaviour.
- **AI output has no authority over safety.** Interpretation must stay outside the fixed hardware limits and safety controller.

Use at your own risk, under the MIT and CERN-OHL-P-2.0 disclaimers of warranty.
