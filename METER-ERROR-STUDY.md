# First reference-grade meter error study - revision B

Status: VERIFIED arithmetic; UNVERIFIED example design assumptions. These are sensitivity calculations, not a completed uncertainty budget or a released divider circuit. Cost is not used to select an amplifier or ADC.

At 30 V, the draft DCV error target 0.05% of reading +1 mV permits 16 mV total. With a hypothetical 9.9 Mohm/100 kohm divider (100:1), the ADC sees 0.3 V and the source resistance at the buffer input is 99 kohm. Input common-mode range, ADC reference, settling and bipolar switching still need design.

| Hypothetical contribution | Input-referred calculation | Engineering implication |
|---|---|---|
| 100 ppm divider ratio error | 30 V x 100 ppm = 3 mV | Nominal resistor tolerance is insufficient; track ratio drift, voltage coefficient, leakage and calibration residual. |
| 50 ppm residual gain/reference error | 30 V x 50 ppm = 1.5 mV | Requires an allocated ADC/reference gain budget after calibration; not implied by a 24/32-bit part. |
| 2 ppm/C reference change over 10 C | 30 V x 20 ppm = 0.6 mV | Illustrative only; use the selected grade's guaranteed limits over the actual temperature interval. |
| 3 uV buffer offset at ADC-side node | 3 uV x 100 = 0.3 mV | Calibrate offset and quantify drift, polarity and gain changes. |
| 300 pA buffer bias through 99 kohm | 300 pA x 99 kohm x 100 = 2.97 mV | A low-offset amplifier can still lose error margin through input bias. |
| 1 nA terminal leakage | 1 nA x 10 Mohm = approximately 10 mV | Protection/contamination leakage can dominate; exact error depends on where current flows. A generic TVS swap is not an equivalent. |
| 1 uA terminal leakage | approximately 10 V using the same small-signal model | Model is outside a small-error regime, but exposes an unsuitable leakage scale. It must not be treated as a precise operating prediction. |
| 1 kohm source resistance loaded by 10 Mohm | unloaded-to-loaded change approx. 3 mV at 30 V | Instrument error and DUT loading are different effects; annotate both. At 10 kohm source resistance loading is approx. 30 mV. |

UNVERIFIED candidate comparison, based on vendor specifications: [OPA189](https://www.ti.com/product/OPA189) lists very low offset but its input bias and positive-rail input headroom still matter. [OPA197](https://www.ti.com/product/OPA197) has lower input-bias specifications at the stated condition but a larger offset specification. Neither is an automatic drop-in winner: offset calibration, guaranteed temperature limits, settling and input protection recovery must decide. Check exact grade/package and datasheet conditions, not a marketplace module label.

Do not sum the illustrative figures as a qualified total: some are maxima, some are hypothetical allocations, temperature correlations are unresolved, and the leakage-path model is incomplete. Next engineering step is a node-by-node fault/leakage model and a worst-case/uncertainty budget covering each range, then component selection and circuit simulation. No cheap module has been declared accurate merely because it converts stable digits.
