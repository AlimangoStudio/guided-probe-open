"""Reproducible low-cost-base evaluation; price never admits deficient hardware."""
from pathlib import Path
import json,csv
ROOT=Path(__file__).resolve().parent

def evaluate():
    candidates=[
      {'candidate':'DPS5005 communication variant','base_PHP_target':1000,'price_verified':False,'voltage_claim_V':50,'current_claim_A':5,'power_claim_W':250,'digital_control':'Modbus documented','decision':'ADAPT_PENDING_BENCH_QUALIFICATION','reason':'Protocol implementation available; exact communication SKU and actual 150W continuous performance must be verified.'},
      {'candidate':'XY5005E / XY5008E listing','base_PHP_target':1000,'price_verified':False,'voltage_claim_V':50,'current_claim_A':5,'power_claim_W':250,'digital_control':'Exact listing/variant UNVERIFIED','decision':'UNVERIFIED_CANDIDATE','reason':'online marketplace listing found; marketing mixes buck/boost and model variants. Do not assume serial support or ratings from title.'},
      {'candidate':'XL4016 potentiometer CC/CV board','base_PHP_target':1000,'price_verified':False,'voltage_claim_V':30,'current_claim_A':5,'power_claim_W':150,'digital_control':'No verified serial interface','decision':'REJECT_AS_IS','reason':'Potentiometer feedback is not software control; DAC replacement requires a complete module-specific loop/protection redesign.'},
      {'candidate':'Low-power 120W/150W-advertised small buck board','base_PHP_target':1000,'price_verified':False,'voltage_claim_V':30,'current_claim_A':5,'power_claim_W':120,'digital_control':'UNVERIFIED','decision':'REJECT_UNDERSPECIFIED','reason':'A 120W limit cannot supply the required 150W. No price-based relaxation is permitted.'}
    ]
    return {'status':'REFERENCE_ARCHITECTURE_NOT_ENERGIZED_OR_FABRICATION_QUALIFIED','requirements':{'output_V':30,'output_A':5,'continuous_W':150},
      'architecture':['Qualified isolated 36V DC source, at least calculated input demand plus engineering derating',
        'Communication-capable CC/CV buck module; factory display/knob hidden or unused, not the workstation UI',
        'Independent hardware voltage/current/power supervision with fixed ceilings and latching fault cutoff',
        'Normally open output disconnect, reverse/backfeed protection and qualified output fuse',
        'Independent output voltage and Kelvin current sensing after disconnect',
        'Independent STOP and local lease watchdog; fault shutdown does not rely on Modbus or PC',
        'Meter/excitation isolation and break-before-make interlock; no internal source-to-meter routing'],
      'calculated_at_assumed_90percent_efficiency':{'output_W':150,'input_W':150/.9,'input_A_at_36V':150/.9/36,'converter_loss_W':150/.9-150},
      'capacitor_example_NOT_a_selected_part':{'output_C_F':.001,'energy_J_at_30V':.5*.001*30**2,'note':'Disconnect/off command does not prove zero residual voltage.'},
      'candidates':candidates,'missing_qualification':['Exact module SKU and firmware','True zero/off behavior and overshoot','150W thermal soak and CC stability','Independent guard/cutoff component design','Backfeed and charged-capacitor fault survival','Calibrated independent V/I accuracy','PCB fabrication service manufacture/assembly quote'],
      'cost_scope':'PHP1000 is an unverified base converter aspiration only; input supply, guards, isolation, sensing, cooling and enclosure are additional.',
      'fabrication_released':False,'physical_supply_tested':False}

if __name__=='__main__':
    d=evaluate();(ROOT/'power-architecture.json').write_text(json.dumps(d,indent=2))
    with (ROOT/'power-alternatives.csv').open('w',newline='',encoding='utf-8-sig') as f:
        w=csv.DictWriter(f,fieldnames=list(d['candidates'][0]));w.writeheader();w.writerows(d['candidates'])
