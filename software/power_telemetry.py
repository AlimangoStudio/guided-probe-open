"""Correlate source telemetry with probe readings; never controls an output.

All times are host monotonic acquisition-window bounds from one host process.
Device clocks must not be substituted. Windows include query/transport latency;
nearby windows do not prove simultaneous ADC sampling or capture transients.
"""
from dataclasses import dataclass, asdict
import math
from dps_supply import encode_setpoints
from workstation import Rejected


@dataclass(frozen=True)
class PowerContext:
    test_id: str
    plan_revision: int
    control_revision: int
    power_epoch: str  # new identity for every source setting/output transition
    commanded_at: float
    requested_voltage_V: float
    requested_current_limit_A: float


@dataclass(frozen=True)
class SupplyTelemetry:
    instrument: str
    boot_id: str
    seq: int
    power_epoch: str
    acquisition_start: float
    acquisition_end: float
    voltage_V: float
    current_A: float
    applied_voltage_V: float | None
    applied_current_limit_A: float | None
    output_state: str  # hardware-reported ON/OFF/UNKNOWN
    regulation: str  # hardware-reported CV/CC/UNKNOWN; never inferred from ratios
    independent_sensing_qualified: bool = False
    simulated: bool = False


@dataclass(frozen=True)
class MeterTelemetry:
    instrument: str
    boot_id: str
    seq: int
    power_epoch: str
    acquisition_start: float
    acquisition_end: float
    target: str
    function: str
    unit: str
    value: float
    status: str = 'OK'
    measurement_qualified: bool = False
    simulated: bool = False


def _finite(*values):
    if any(type(v) not in (int, float) or not math.isfinite(v) for v in values):
        raise Rejected('Finite numeric host timestamps and measurements required')


def correlate(context, supply, meter, *, now, max_age_s=1.0, max_window_s=0.25):
    """Timing limits are draft software policy, not a measurement accuracy claim."""
    _finite(now, context.commanded_at, max_age_s, max_window_s)
    if not 0 < max_window_s <= max_age_s or context.commanded_at > now:
        raise Rejected('Invalid acquisition timing policy or future command')
    if not context.test_id or not context.power_epoch:
        raise Rejected('Test and power-transition identities required')
    if any(type(v) is not int or v < 0 for v in (context.plan_revision, context.control_revision)):
        raise Rejected('Nonnegative exact revisions required')
    encode_setpoints(context.requested_voltage_V, context.requested_current_limit_A)
    for sample in (supply, meter):
        _finite(sample.acquisition_start, sample.acquisition_end)
        if not sample.instrument or not sample.boot_id or type(sample.seq) is not int or sample.seq < 0:
            raise Rejected('Instrument identity, boot identity and sequence required')
        if not sample.acquisition_start <= sample.acquisition_end <= now:
            raise Rejected('Invalid acquisition window or future sample')
        if type(sample.simulated) is not bool:
            raise Rejected('Explicit simulation provenance required')
        if sample.power_epoch != context.power_epoch:
            raise Rejected('Samples belong to a different source setting/output transition')
        if sample.acquisition_start < context.commanded_at:
            raise Rejected('Pre-command sample cannot describe this source transition')
    _finite(supply.voltage_V, supply.current_A, meter.value)
    if meter.function != 'VOLT:DC' or meter.unit != 'V':
        raise Rejected('Powered correlation supports DC voltage probing; excitation functions are incompatible')
    if not meter.target or supply.output_state not in ('ON', 'OFF', 'UNKNOWN') or supply.regulation not in ('CV', 'CC', 'UNKNOWN'):
        raise Rejected('Explicit target and supported hardware states required')
    if type(supply.independent_sensing_qualified) is not bool or type(meter.measurement_qualified) is not bool:
        raise Rejected('Explicit measurement qualification required')
    issues = []
    if supply.simulated != meter.simulated:
        issues.append('MIXED_SIMULATION_AND_PHYSICAL')
    if supply.simulated or meter.simulated:
        issues.append('SIMULATION_ONLY')
    if not supply.independent_sensing_qualified:
        issues.append('SOURCE_SENSING_UNQUALIFIED')
    if not meter.measurement_qualified:
        issues.append('METER_UNQUALIFIED')
    if meter.status != 'OK':
        issues.append('METER_STATUS_' + str(meter.status))
    earliest = min(supply.acquisition_start, meter.acquisition_start)
    latest = max(supply.acquisition_end, meter.acquisition_end)
    if now - earliest > max_age_s:
        issues.append('STALE_ACQUISITION')
    if latest - earliest > max_window_s:
        issues.append('ACQUISITION_SPAN_TOO_WIDE')
    if supply.output_state != 'ON':
        issues.append('OUTPUT_NOT_REPORTED_ON')
    if supply.regulation == 'UNKNOWN':
        issues.append('REGULATION_STATE_UNKNOWN')
    for actual, requested in ((supply.applied_voltage_V, context.requested_voltage_V),
                              (supply.applied_current_limit_A, context.requested_current_limit_A)):
        if actual is None:
            issues.append('APPLIED_SETPOINT_UNKNOWN')
        else:
            _finite(actual)
            if not math.isclose(actual, requested, rel_tol=0, abs_tol=1e-9):
                issues.append('APPLIED_SETPOINT_MISMATCH')
    # Retain out-of-envelope readings: hiding them would lose fault evidence.
    if not 0 <= supply.voltage_V <= 30 or not 0 <= supply.current_A <= 5 or supply.voltage_V * supply.current_A > 150:
        issues.append('SOURCE_MEASUREMENT_OUTSIDE_OPERATING_ENVELOPE')
    return {
        'schema': 1, 'record_kind': 'CORRELATED_POWER_AND_PROBE',
        'context': asdict(context), 'supply': asdict(supply), 'meter': asdict(meter),
        'recorded_at_monotonic': now, 'acquisition_span_s': latest - earliest,
        'policy': {'max_age_s': max_age_s, 'max_window_s': max_window_s, 'qualification': 'UNVERIFIED_DRAFT'},
        'issues': sorted(set(issues)), 'usable_for_diagnostic_context': not issues,
        'simultaneous_sampling_proven': False,
        'diagnosis': None, 'output_enable_authorized': False,
    }


def current_view(record, *, now, test_id, plan_revision, control_revision, active):
    """Historical telemetry stays stored but expires on time/step/control changes."""
    if record is None:
        return None
    context = record['context']
    fresh = (active and context['test_id'] == test_id
             and context['plan_revision'] == plan_revision
             and context['control_revision'] == control_revision
             and 0 <= now - min(record['supply']['acquisition_start'], record['meter']['acquisition_start'])
             <= record['policy']['max_age_s'])
    return {**record, 'current_evidence': fresh,
            'usable_for_diagnostic_context': fresh and record['usable_for_diagnostic_context']}
