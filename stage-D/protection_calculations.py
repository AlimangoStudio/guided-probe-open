"""Fault/cooling arithmetic, explicitly not a component survival qualification."""
from pathlib import Path
import json,math

def calculate():
    voltage=450;cap=470e-6;r=100000;threshold=.05
    watts=100+150*(1/.9-1)
    return {'status':'VERIFIED_ARITHMETIC_WITH_UNVERIFIED_DESIGN_ASSUMPTIONS',
            'fault':{'voltage_V':voltage,'capacitance_F':cap,'stored_energy_J':.5*cap*voltage**2,
                     'low_impedance_ohm_assumed':1,'prospective_initial_current_A':voltage,
                     'note':'1 ohm is a sensitivity example, not a measured source impedance or fuse test. TVS pulse watts alone cannot qualify this fault.'},
            'HV_bleeder_study_NOT_IMPLEMENTED_OR_AUTHORIZED':{
                'resistance_ohm':r,'initial_W':voltage**2/r,'time_constant_s':r*cap,
                'ideal_time_to_50mV_s':r*cap*math.log(voltage/threshold),
                'per_resistor_if_five_equal_series':{'voltage_V':voltage/5,'initial_W':voltage**2/r/5,'absorbed_J':.5*cap*voltage**2/5},
                'status':'UNVERIFIED_PULSE_RATINGS_LEAKAGE_CONTACT_AND_REBOUND; NOT A V1 DISCHARGE RATING'},
            'cooling':{'load_plus_source_losses_W':watts,'air_density_kg_m3_assumed':1.165,
                       'specific_heat_J_kgK_assumed':1006,'air_temperature_rise_K_assumed':15,
                       'ideal_airflow_CFM':watts/(1.165*1006*15)*2118.88,
                       'status':'IDEAL_ENERGY_BALANCE_ONLY; fan system curve, recirculation, pressure losses and stalled-fan cutoff unqualified'},
            'release':{'electrical':False,'thermal':False,'450V_survival':False}}

if __name__=='__main__':
    d=calculate();Path(__file__).with_suffix('.json').write_text(json.dumps(d,indent=2));print(json.dumps(d,indent=2))
