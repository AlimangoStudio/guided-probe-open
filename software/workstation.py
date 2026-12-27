"""Hardware-independent, fail-closed measurement foundation. Standard library only.

No physical instrument is opened by the demo. Not a safety controller.
"""
from __future__ import annotations

import argparse
from collections import deque
from dataclasses import asdict, dataclass
import hashlib
import html
import json
import math
from pathlib import Path
import statistics
import time
from typing import Protocol


class Rejected(ValueError):
    pass


@dataclass(frozen=True)
class Reading:
    seq: int
    target: str
    mode: str
    value: float
    unit: str
    timestamp: float
    status: str = "OK"
    contact: str = "UNKNOWN"
    simulated: bool = False


@dataclass(frozen=True)
class Capabilities:
    identity: str
    modes: frozenset[str]
    isolation_qualified: bool = False
    excitation_interlock_qualified: bool = False
    outputs_qualified: bool = False


@dataclass(frozen=True)
class Point:
    x: float
    y: float
    evidence: str
    verified: bool


@dataclass(frozen=True)
class ProbePlan:
    target: str
    photo_sha256: str
    red: Point
    black: Point
    mode: str
    expected_min: float
    expected_max: float
    unit: str
    simulated: bool = False

    def validate(self):
        if not self.target or len(self.photo_sha256) != 64:
            raise Rejected("Missing target or photo identity")
        try:
            int(self.photo_sha256, 16)
        except ValueError as exc:
            raise Rejected("Invalid photo hash") from exc
        for point in (self.red, self.black):
            if not point.verified or not point.evidence:
                raise Rejected("Unverified test point; automatic test forbidden")
            if not all(math.isfinite(v) and 0 <= v <= 1 for v in (point.x, point.y)):
                raise Rejected("Coordinates must be normalized within original image")
        if not all(math.isfinite(v) for v in (self.expected_min, self.expected_max)):
            raise Rejected("Expected limits must be finite")
        if self.expected_min > self.expected_max:
            raise Rejected("Expected limits reversed")
        if self.mode not in UNITS or self.unit != UNITS[self.mode]:
            raise Rejected("Unsupported mode/unit combination")


UNITS = {"VOLT:DC": "V", "RES": "OHM", "CONT": "OHM", "DIOD": "V",
         "CAP": "F", "ESR": "OHM", "LOWR": "OHM", "CLAMP": "A"}
ENERGIZING_MODES = {"RES", "CONT", "DIOD", "CAP", "ESR", "LOWR"}


def admit(plan: ProbePlan, caps: Capabilities, residual: Reading | None,
          now: float, *, residual_limit: float = 0.05):
    """PC preflight, in addition to independent physical safety circuits.

    50mV is an uncommissioned demo policy; hardware must independently gate.
    """
    plan.validate()
    if not math.isfinite(now) or not math.isfinite(residual_limit) or residual_limit <= 0:
        raise Rejected("Invalid policy/time")
    if plan.mode not in caps.modes:
        raise Rejected("Instrument lacks requested capability")
    if not caps.isolation_qualified and not plan.simulated:
        raise Rejected("Physical computer isolation not qualified")
    if plan.mode in ENERGIZING_MODES:
        if not caps.excitation_interlock_qualified:
            raise Rejected("Excitation protection not qualified")
        if residual is None or residual.target != plan.target:
            raise Rejected("No residual reading for this target")
        if residual.simulated != plan.simulated:
            raise Rejected("Simulated evidence cannot authorize real hardware")
        if (residual.mode != "VOLT:DC" or residual.unit != "V" or
                residual.status != "OK" or residual.contact != "VERIFIED" or
                not math.isfinite(residual.value) or not math.isfinite(residual.timestamp) or
                not 0 <= now - residual.timestamp <= 0.5 or
                abs(residual.value) > residual_limit):
            raise Rejected("Residual voltage not safely established")
    return True


class Instrument(Protocol):
    capabilities: Capabilities

    def configure(self, mode: str) -> None: ...
    def read(self, target: str, now: float) -> Reading: ...
    def abort(self) -> None: ...


class LineTransport(Protocol):
    def write(self, command: str) -> None: ...
    def query(self, command: str) -> str: ...


class OpenOscDmm:
    """OpenOSC parallel-DMM profile; voltage-only until physical qualification.

    Inject an application-owned serial/VISA transport. No arbitrary commands from AI.
    Uses READ? for a fresh reading. CONTACT_UNKNOWN prevents unattended acceptance.
    """
    def __init__(self, transport: LineTransport, *, isolation_qualified=False):
        self.transport = transport
        identity = transport.query("*IDN?").strip()
        if not identity:
            raise Rejected("Empty instrument identity")
        self.capabilities = Capabilities(identity, frozenset({"VOLT:DC"}),
                                         isolation_qualified=isolation_qualified)
        self.seq = 0
        self.mode = None

    def configure(self, mode):
        if mode != "VOLT:DC" or not self.capabilities.isolation_qualified:
            raise Rejected("Only qualified-isolation DC voltage profile enabled")
        self.transport.write("SYST:PAR ON")
        self.transport.write("DMM:CONF:VOLT:DC")
        if self.transport.query("*OPC?").strip() != "1":
            raise Rejected("Instrument not ready")
        self.mode = mode

    def read(self, target, now):
        if self.mode is None:
            raise Rejected("Not configured")
        raw = self.transport.query("DMM:READ?").strip()
        try:
            value = float(raw)
        except ValueError as exc:
            raise Rejected("Non-numeric/overload instrument reply") from exc
        if not math.isfinite(value) or abs(value) > 30:
            raise Rejected("Invalid or beyond the 30V operating envelope")
        self.seq += 1
        return Reading(self.seq, target, self.mode, value, "V", now,
                       contact="UNKNOWN")

    def abort(self):
        # This adapter exposes no source/load/generator output capability.
        # Local cancellation cannot physically disconnect an external meter.
        self.mode = None


class SimulatedMeter:
    def __init__(self, values):
        self.values = iter(values)
        self.seq = 0
        self.mode = None
        self.range_value = None
        self.capabilities = Capabilities("SIMULATOR,NO_HARDWARE,0,0.1",
                                         frozenset(UNITS))

    def configure(self, mode, range_value=None):
        if mode not in self.capabilities.modes:
            raise Rejected("Unsupported simulated mode")
        self.mode = mode
        self.range_value = range_value

    def read(self, target, now):
        if self.mode is None:
            raise Rejected("Not configured")
        self.seq += 1
        value=next(self.values) if self.mode=='VOLT:DC' else {'RES':1000.,'CONT':.2,'DIOD':.65,'CAP':100e-6,'ESR':.2,'LOWR':.005,'CLAMP':2.}[self.mode]
        status='OVERRANGE' if self.range_value is not None and abs(value)>self.range_value else 'OK'
        return Reading(self.seq, target, self.mode, value,
                       UNITS[self.mode], now, status=status, contact="VERIFIED", simulated=True)

    def abort(self):
        self.mode = None


class StableWindow:
    """Require fresh consecutive contact-valid readings across a time window."""
    def __init__(self, target, mode, *, count=5, span=0.4, abs_tol=0.01,
                 rel_tol=0.001, max_age=0.5, max_gap=0.3, simulated=False):
        if count < 2 or any(not math.isfinite(x) or x < 0 for x in
                            (span, abs_tol, rel_tol, max_age, max_gap)):
            raise Rejected("Invalid stability policy")
        self.target, self.mode = target, mode
        self.samples = deque(maxlen=count)
        self.span, self.abs_tol, self.rel_tol = span, abs_tol, rel_tol
        self.max_age, self.max_gap = max_age, max_gap
        self.simulated = simulated
        self.last_seq = -1
        self.last_timestamp = -math.inf

    def push(self, reading: Reading, now: float):
        valid = (math.isfinite(now) and reading.target == self.target and
                 reading.mode == self.mode and reading.unit == UNITS.get(self.mode) and
                 reading.status == "OK" and reading.contact == "VERIFIED" and
                 reading.simulated == self.simulated and math.isfinite(reading.value) and
                 math.isfinite(reading.timestamp) and
                 0 <= now - reading.timestamp <= self.max_age and
                 reading.seq > self.last_seq and reading.timestamp > self.last_timestamp)
        if not valid:
            self.samples.clear()
            return None
        if reading.timestamp - self.last_timestamp > self.max_gap:
            self.samples.clear()
        self.last_seq, self.last_timestamp = reading.seq, reading.timestamp
        self.samples.append(reading)
        if len(self.samples) < self.samples.maxlen:
            return None
        if self.samples[-1].timestamp - self.samples[0].timestamp + 1e-9 < self.span:
            return None
        values = [r.value for r in self.samples]
        mean = statistics.fmean(values)
        if max(values) - min(values) > max(self.abs_tol, self.rel_tol * abs(mean)):
            return None
        return mean


def overlay_svg(photo: Path, plan: ProbePlan, width: int, height: int) -> str:
    """Overlay original bytes, not a generated or re-created PCB photograph.

    Dimensions refer to original stored pixels. Caller must apply/verify EXIF
    orientation before assigning coordinates; do not use a resized screenshot.
    """
    import base64
    plan.validate()
    data = photo.read_bytes()
    if hashlib.sha256(data).hexdigest() != plan.photo_sha256:
        raise Rejected("Photo changed; annotation identity invalid")
    if width <= 0 or height <= 0:
        raise Rejected("Invalid image dimensions")
    from photos import decode_original
    view=decode_original(data)
    if (view.width,view.height)!=(width,height):
        raise Rejected("Dimensions differ from EXIF-oriented original view")
    mime='image/png';data=view.png
    embedded = base64.b64encode(data).decode("ascii")
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
             '<metadata>'+html.escape(json.dumps(view.manifest()|{'coordinate_frame':'EXIF_ORIENTED_ORIGINAL_VIEW_NORMALIZED'}))+'</metadata>',
             f'<image width="{width}" height="{height}" href="data:{mime};base64,{embedded}"/>']
    radius = max(4, min(width, height) * 0.025)
    for label, color, p in (("RED", "#e52323", plan.red), ("BLACK", "#111111", plan.black)):
        x, y = p.x * width, p.y * height
        parts.append(f'<circle cx="{x}" cy="{y}" r="{radius}" fill="none" stroke="white" stroke-width="6"/>')
        parts.append(f'<circle cx="{x}" cy="{y}" r="{radius}" fill="none" stroke="{color}" stroke-width="3"/>')
        parts.append(f'<text x="{max(0, x-radius)}" y="{max(12, y-radius-4)}" fill="{color}" stroke="white" stroke-width="0.4" font-size="{max(12, radius)}">{label}</text>')
    parts.append(f'<title>{html.escape(plan.target)} - original image coordinate overlay</title></svg>')
    return "\n".join(parts)


READING_SOURCES = ("INSTRUMENT", "TYPED_BY_USER")


def record_measurement(path: Path, plan: ProbePlan, readings: list[Reading], value: float | None, *, step_metadata=None, execution=None,
                       source="INSTRUMENT", overload_within=False):
    """One record shape for every reading source.

    INSTRUMENT: fresh contact-verified readings from a connected instrument.
    TYPED_BY_USER: manual mode; one value the person read from a hand-held
    meter and typed. value None with status OVERLOAD means the meter showed
    OL (or "1"); overload_within says whether OL is the expected answer.
    """
    plan.validate()
    if source not in READING_SOURCES:
        raise Rejected("Unknown reading source")
    if source == "INSTRUMENT":
        if not readings or value is None or not math.isfinite(value):
            raise Rejected("Missing evidence")
        if any((r.target, r.mode, r.unit, r.simulated, r.status, r.contact) !=
               (plan.target, plan.mode, plan.unit, plan.simulated, "OK", "VERIFIED")
               or not math.isfinite(r.value) or not math.isfinite(r.timestamp) for r in readings):
            raise Rejected("Reading evidence differs from plan or is invalid")
        interpretation = "WITHIN_EXPECTED" if plan.expected_min <= value <= plan.expected_max else "OUTSIDE_EXPECTED"
    else:
        if len(readings) != 1:
            raise Rejected("A typed result is exactly one reading")
        r = readings[0]
        if ((r.target, r.mode, r.unit, r.simulated, r.contact) !=
                (plan.target, plan.mode, plan.unit, plan.simulated, "USER_REPORTED")
                or not math.isfinite(r.timestamp)):
            raise Rejected("Typed reading differs from plan or is invalid")
        if r.status == "OVERLOAD":
            if value is not None or r.value is not None:
                raise Rejected("An OL reading carries no number")
            interpretation = "WITHIN_EXPECTED" if overload_within else "OUTSIDE_EXPECTED"
        elif r.status == "OK":
            if (value is None or isinstance(value, bool) or not math.isfinite(value) or r.value != value):
                raise Rejected("Typed value missing or not finite")
            interpretation = "WITHIN_EXPECTED" if plan.expected_min <= value <= plan.expected_max else "OUTSIDE_EXPECTED"
        else:
            raise Rejected("Unsupported typed reading status")
    if step_metadata is not None:
        from learning import validate_why
        validate_why(step_metadata.get('why_this_test'))
    entry = {"schema": 2, "verification": "SIMULATED" if plan.simulated else "UNVERIFIED_PHYSICAL",
             "source": source,
             "plan": asdict(plan), "value": value, "readings": [asdict(r) for r in readings],
             "interpretation": interpretation,
             "diagnosis": None}
    if step_metadata is not None:entry['diagnostic_step']=dict(step_metadata)
    if execution is not None:entry['execution']=dict(execution)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(entry, allow_nan=False) + "\n")
    return entry


def demo(destination: Path):
    # Synthetic fixture only. No charger point or physical measurement is invented.
    plan = ProbePlan("synthetic-fixture/rail", "0" * 64,
                     Point(.2, .3, "synthetic fixture", True),
                     Point(.8, .7, "synthetic fixture", True),
                     "VOLT:DC", 20.5, 21.5, "V", simulated=True)
    meter = SimulatedMeter([21.002, 21.001, 21.003, 21.002, 21.001, 21.002])
    admit(plan, meter.capabilities, None, 0.0)
    meter.configure(plan.mode)
    stable = StableWindow(plan.target, plan.mode, simulated=True)
    value = None
    try:
        for i in range(6):
            reading = meter.read(plan.target, i * .1)
            value = stable.push(reading, reading.timestamp)
            if value is not None:
                entry = record_measurement(destination, plan, list(stable.samples), value)
                print(json.dumps({"status": entry["verification"], "stable_value": value,
                                  "unit": plan.unit, "record": str(destination)}, indent=2))
                return entry
        raise Rejected("No stable reading")
    finally:
        meter.abort()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--demo", action="store_true", help="Synthetic data only; no hardware")
    parser.add_argument("--output", type=Path, default=Path("demo-measurements.jsonl"))
    args = parser.parse_args()
    if not args.demo:
        parser.error("Only --demo is exposed; physical transports are not commissioned")
    demo(args.output)
