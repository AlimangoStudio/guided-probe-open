"""Offline DUT power-plan screening, not a hardware interlock or output driver.

Even an accepted plan cannot enable power. Physical release remains withheld.
Evidence labels are case-authoring inputs, not authenticated hardware proofs.
"""
from dataclasses import dataclass
from dps_supply import encode_setpoints
from learning import validate_why
from workstation import Rejected


@dataclass(frozen=True)
class DutPowerPlan:
    device: str
    target_section: str
    connection_kind: str
    voltage_V: float
    current_limit_A: float
    positive_point: str
    return_point: str
    connection_evidence: str
    connection_status: str
    why_this_test: str
    measurement_function: str = 'DCV'


def screen_power_plan(plan: DutPowerPlan):
    """Check existing bench limits and evidence; produce no instrument command."""
    if plan.connection_kind != 'VERIFIED_LOW_VOLTAGE_DC_RAIL':
        raise Rejected('This source cannot power a mains input; USB PD needs its own qualified negotiation path')
    if plan.measurement_function != 'DCV':
        raise Rejected('This powered plan supports voltage monitoring only; continuity and other excitation require source OFF')
    if not plan.device.strip() or not plan.target_section.strip():
        raise Rejected('Identify the actual device and circuit section')
    if plan.connection_status not in ('VERIFIED', 'UNVERIFIED', 'BLOCKED'):
        raise Rejected('Explicit connection evidence status required')
    voltage_counts, current_counts = encode_setpoints(plan.voltage_V, plan.current_limit_A)
    if voltage_counts == 0 or current_counts == 0:
        raise Rejected('A powered test requires positive voltage and a positive bounded current limit')
    validate_why(plan.why_this_test)
    blockers = []
    if (plan.connection_status != 'VERIFIED' or not plan.connection_evidence.strip()
            or not plan.positive_point.strip() or not plan.return_point.strip()
            or plan.positive_point.strip() == plan.return_point.strip()):
        blockers.append('Verify rail voltage, polarity, distinct connection points and their original-photo evidence')
    blockers.extend((
        'Qualify independent source cutoff, voltage/current limits, sensing and isolation',
        'Prove residual-voltage, backfeed and incompatible-mode interlocks on physical hardware',
    ))
    return {
        'status': 'BLOCKED',
        'purpose': 'POWER_DEVICE_UNDER_TEST_WITHOUT_DEVICE_MAINS_CONNECTION',
        'requested_voltage_V': voltage_counts / 100,
        'requested_current_limit_A': current_counts / 1000,
        'requested_power_ceiling_W': voltage_counts * current_counts / 100000,
        'connection_evidence_status': plan.connection_status,
        'why_this_test': plan.why_this_test,
        'blockers': blockers,
        'output_enable_authorized': False,
        'mains_stage_verified_by_this_test': False,
        'physical_measurement_performed': False,
    }
