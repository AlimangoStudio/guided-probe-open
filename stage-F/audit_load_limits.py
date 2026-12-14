"""Audit the actual load schematic's remaining current/power limitations."""
from pathlib import Path
import hashlib,json
from fault_latch_source import load_revision
ROOT=Path(__file__).resolve().parent


def audit():
    parts={p.ref:p for p in load_revision()}
    # Values are taken from the source parts, not guessed from a board preview.
    if parts['R6'].value!='95k3 0.1%' or parts['R7'].value!='10k 0.1%':
        raise ValueError('Threshold changed: update and review the electrical model')
    if any(parts[ref].value!='13FPR100E 0R1 3W Kelvin' for ref in ('R11','R12')):
        raise ValueError('Shunt changed: update and review the electrical model')
    reference=2.5;upper=95300;lower=10000;shunt=.1
    nominal_threshold=reference*lower/(upper+lower)
    # Comparator max offset over -40..125 C: TI TLV1702 SBOS589D section 7.6.
    offset=.0055
    # Reference and shunt tolerances remain explicit illustrative assumptions:
    # no exact qualified reference or shunt MPN has been selected on this board.
    high_threshold=reference*1.001*(lower*1.001)/(upper*.999+lower*1.001)
    nominal_total=2*nominal_threshold/shunt
    upper_total=2*(high_threshold+offset)/(shunt*.99)
    total_budget_threshold=reference*1.002*(lower*1.002)/(upper*.998+lower*1.002)
    total_budget_current=2*(total_budget_threshold+offset)/(shunt*.98)
    comparator=parts['U3']
    has_latch_harness=(comparator.pins[1]=='OC_FAULT_N' and comparator.pins[7]=='OC_FAULT_N'
                       and parts['J3'].pins[5]=='RELEASE_BASE')
    return dict(status='BLOCKED_ELECTRICAL_RELEASE',
        nominal_branch_trip_A=nominal_threshold/shunt,nominal_total_trip_A=nominal_total,
        illustrative_worst_case_total_trip_A=upper_total,
        conditional_total_budget_trip_A=total_budget_current,
        total_budget_assumptions=dict(reference_fraction=.002,resistors_fraction=.002,shunt_fraction=.02,
            includes_temperature_and_aging=True,exact_assembly_qualified=False),
        illustrative_assumptions=dict(reference_tolerance=.001,threshold_resistors_tolerance=.001,
                                     shunt_tolerance=.01,comparator_max_offset_V=offset),
        nominal_input_power_at_30V_and_branch_trip_W=30*nominal_total,
        global_current_cap_demonstrated=False,independent_100W_power_limit_present=False,
        hardware_fault_latch_harness_present=has_latch_harness,
        independent_monitor_kelvin_header_present='J4' in parts,
        independent_monitor_prototype_present=True,
        development_power_parts_selected=True,
        missing=['Qualified total-current and 100W power limiting; monitor prototype needs validity supervision and commissioning',
                 'Physical qualification of selected shunts, lead forming and high-current connector',
                 'MOSFET DC SOA and current-sharing verification',
                 'Control-loop stability and compensation',
                 'Temperature/fan/rail-valid monitors wired into the independent loop',
                 'Fault guard, reverse/backfeed cutoff and physical qualification'],
        datasheet='https://www.ti.com/lit/ds/symlink/tlv1702.pdf',
        fabrication_released=False,energized_operation_authorized=False)


def main():
    result=audit()
    path=ROOT/'electronics/load_cc/load_cc.kicad_sch'
    result['schematic_sha256']=hashlib.sha256(path.read_bytes()).hexdigest()
    (ROOT/'load-protection-audit.json').write_text(json.dumps(result,indent=2))
    print(json.dumps(result,indent=2))


if __name__=='__main__':main()
