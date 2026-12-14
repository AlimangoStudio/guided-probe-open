"""Executable design sensitivities. Calculations are not physical qualification."""
from pathlib import Path
import json
import math

ROOT=Path(__file__).resolve().parent


def calculate(c):
    d=c["divider"]; rt=d["series_count"]*d["series_ohm"]; rb=d["bottom_ohm"]
    total=rt+rb; ratio=total/rb; rth=rt*rb/total; voltage=30
    contributions={
      "calibrated_ratio_residual_mV":voltage*d["calibration_residual_ppm"]*1e-3,
      "ratio_TCR_worst_direction_mV":voltage*(rt/total)*2*d["resistor_tcr_ppm_C"]*d["temperature_delta_C"]*1e-3,
      "buffer_drift_mV":d["buffer_offset_drift_uV_C"]*d["temperature_delta_C"]*ratio/1000,
      "buffer_bias_mV":d["buffer_bias_design_pA"]*1e-12*rth*ratio*1000,
      "terminal_leakage_approx_mV":d["protection_leakage_design_pA"]*1e-12*rt*1000,
      "reference_temp_mV":voltage*d["reference_tcr_ppm_C"]*d["temperature_delta_C"]*1e-3,
      "ADC_linearity_allocation_mV":voltage*d["adc_linearity_design_ppm"]*1e-3,
      "ADC_noise_allocation_mV":d["adc_noise_input_referred_mV"]}
    bound=voltage*.0005*1000+1
    l=c["load"]; per=l["power_W"]/l["devices"]
    sink=l["ambient_C"]+l["power_W"]*l["sink_RthetaSA_C_W"]
    case=sink+per*l["interface_RthetaCS_C_W"]
    junction=case+per*l["device_RthetaJC_C_W"]
    source=c["source"]; fault=c["fault"]
    return {"status":"CALCULATED_WITH_UNVERIFIED_ASSUMPTIONS_NOT_QUALIFIED",
      "meter":{"input_resistance_ohm":total,"divider_ratio":ratio,"buffer_source_resistance_ohm":rth,
        "ADC_input_at_30V":voltage/ratio,"contributions":contributions,
        "worst_case_allocated_sum_mV":sum(contributions.values()),"draft_bound_mV":bound,
        "allocation_fits_at_30V_only":sum(contributions.values())<=bound,
        "open_terms":["Measured protection leakage versus voltage/temperature/humidity","Guaranteed buffer bias over calibration envelope","Divider voltage coefficient and long-term stability","Relay charge/leakage and all lower ranges","Actual ADC/reference gain and calibration uncertainty"]},
      "fault":{"stored_J":.5*fault["C_F"]*fault["V"]**2,
        "divider_current_A":fault["V"]/total,"per_upper_resistor_V":fault["V"]/total*d["series_ohm"],
        "per_upper_resistor_W":(fault["V"]/total)**2*d["series_ohm"],
        "unguarded_divider_node_V":fault["V"]/ratio,
        "voltage_path_safe_without_guard":False,
        "statement":"Divider-node voltage exceeds the selected +/-2.5V ADC rails. No 450V survival claim. Low-impedance paths need a separate guard."},
      "load":{"per_device_W":per,"sink_C":sink,"case_C":case,"junction_C":junction,
        "case_within_70C_target":case<=l["maximum_case_C"],"junction_within_design_limit":junction<=l["design_junction_limit_C"],
        "required_sink_Rtheta_for_case_limit":(l["maximum_case_C"]-l["ambient_C"]-per*l["interface_RthetaCS_C_W"])/l["power_W"],
        "status":"THERMAL_MODEL_ONLY_SOA_AIRFLOW_AND_CONTACT_UNVERIFIED"},
      "source":{"loss_W":source["output_W"]*(1/source["assumed_efficiency"]-1),
        "input_A":source["output_W"]/source["assumed_efficiency"]/source["input_V"],
        "status":"ASSUMED_EFFICIENCY_NOT_MEASURED"},
      "isolation":{"status":"BLOCKED_NUMERIC_RATING_NOT_ASSIGNED",
        "required_inputs":["Working voltage and fault common-mode for each barrier","Insulation class and pollution degree","Altitude material CTI and coating qualification","Required impulse/withstand/leakage limits from applicable standards","All shield/earth/debug/adapter paths"],
        "clearance_is_not_certified_by_enclosure_partition":True}}


if __name__=="__main__":
    result=calculate(json.loads((ROOT/"design.json").read_text()))
    (ROOT/"calculations.json").write_text(json.dumps(result,indent=2))
    print(json.dumps(result,indent=2))
