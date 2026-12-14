# General-purpose optimization - engineering recommendation

The owner requested broader general-purpose use on December 8, rather than limiting
the instrument to small electronics. These targets guide the next design work;
they are not measured capabilities or authorization to energize unqualified hardware.

## Generator

Recommended class: two synchronized channels, sine frequency through 60 MHz,
square/pulse/arbitrary waveforms, sweep, burst and modulation. Target up to
20 Vpp into high impedance or 10 Vpp into 50 ohms at lower frequencies.
The allowed amplitude must decrease according to the selected hardware's verified
frequency/load envelope; the headline maximum amplitude and frequency are not
simultaneously assumed. Offset plus signal peak must remain within the admitted
terminal-voltage envelope.

The [Siglent SDG1000X family](https://siglentna.com/waveform-generators/sdg1000x-series-functionarbitrary-waveform-generators/)
is a documentary benchmark for two-channel 60 MHz, 150 MSa/s, 14-bit operation
and 20 Vpp through 10 MHz. This is a reference capability class, not a purchased
or selected device. Actual interfaces, channel grounding, output protection,
amplitude/frequency curves and qualified adapter behavior still need verification.

## Current measurement

Recommended architecture: an interchangeable AC/DC clamp input with explicitly
identified probe profiles, a sensitive low-current probe, and a higher-current
probe supporting up to 100 A peak. A single maximum-current label does not specify
low-current accuracy, RMS capability or waveform bandwidth.

The [Pico TA189](https://www.picotech.com/accessories/current-probes/30-a-precision-current-probe-bnc)
illustrates precision AC/DC measurement to 30 A with a 100 mV/A output and
DC-to-100 kHz response. The [Micsig CP2100 series](https://www.micsig.com/index.php/CP2100SeriesLow-Frequency/23.html)
illustrates interchangeable 10 A / 100 A peak ranges and waveform bandwidth up to
2.5 MHz. Its high-current accuracy limits must not be replaced with the low-range
accuracy. Neither example is a qualified workstation accessory yet.

Each commissioned profile must identify exact model/revision, actual range,
volts-per-ampere gain, signed polarity, peak/RMS limits, bandwidth, load impedance,
zeroing procedure and required power. Different hardware revisions can have
different gains and power requirements. No current value may be labelled qualified
using an assumed range or gain. Probe/lead/connector safety ratings do not grant
a system safety rating.

The existing two-channel 50 MHz scope minimum and 30 V direct meter-probe ceiling
remain unchanged. A clamp accessory's higher current capacity does not raise
source/load limits or authorize direct mains probing. No parts have been ordered.
Publication of the unfinished project does not change hardware qualification status.
