"""Source-derived static envelope of the analog monitor, with explicit assumptions.

This is deterministic bounding arithmetic, not a transient simulation, electrical
qualification or a worst-case guarantee for unselected hardware and harnesses.
"""
from pathlib import Path
import hashlib,json,math
from load_monitor_source import parts
ROOT=Path(__file__).resolve().parent


def resistance(value):
    token=value.split()[0]
    if 'k' in token:
        a,b=token.split('k');return float(a)*1000+(float('0.'+b)*1000 if b else 0)
    return float(token)


def component_values():
    return {p.ref:resistance(p.value) for p in parts() if p.ref.startswith('R')}


def transfer(voltage,current_a,current_b):
    if not all(math.isfinite(x) and x>=0 for x in (voltage,current_a,current_b)):
        raise ValueError('Use finite forward-polarity operating points')
    if voltage>30 or current_a+current_b>5:
        raise ValueError('Outside the declared 30 V / 5 A analysis domain')
    r=component_values();ia=.1*(1+49400/r['R1'])*current_a;ib=.1*(1+49400/r['R2'])*current_b
    avg=(ia/r['R3']+ib/r['R4'])/(1/r['R3']+1/r['R4'])
    total=avg*(1+r['R5']/r['R6'])
    divided=voltage*r['R10']/sum(r['R'+str(i)] for i in (7,8,9,10))
    if max(abs(ia),abs(ib),abs(total),abs(divided))>10:
        raise ValueError('Outside multiplier/analog model input range')
    product=total*divided/10;threshold=2.5*(1+r['R11']/r['R12'])
    compare=total*r['R14']/(r['R13']+r['R14'])
    return dict(current_signal_V=total,voltage_signal_V=divided,power_signal_V=product,
                power_threshold_V=threshold,power_fault=product>=threshold,current_fault=compare>=2.5)


def bounds():
    r=component_values()
    if r['R1']!=r['R2'] or r['R3']!=r['R4']:
        raise ValueError('Unequal branches require a new interval derivation')
    t=.002 # Required TOTAL resistor budget, including temperature and aging.
    ref=.002;shunt=.02 # Required TOTAL budgets; exact parts are still unselected.
    dt=65 # -40..85 C AD633A range, relative to 25 C nominal.
    ge=.0015+35e-6*dt
    gmin=1+49400/(r['R1']*(1+t));gmax=1+49400/(r['R1']*(1-t))
    # Each passive averaging weight is >= (1-t)/2. Both branch outputs are
    # nonnegative in this domain; bound unequal positive branch currents too.
    summer_min=1+(r['R5']*(1-t))/(r['R6']*(1+t))
    ki=gmin*(1-ge)*.1*(1-shunt)*summer_min*(1-t)/2
    io=2*(gmax*(.000150+2e-6*dt)+(.000700+10e-6*dt))+.001
    kv=r['R10']*(1-t)/(sum(r['R'+str(i)]*(1+t) for i in (7,8,9))+r['R10']*(1-t))
    vo=.0005 # Buffered voltage offset allocation; board/harness error not included.
    th=2.5*(1+ref)*(1+r['R11']*(1+t)/(r['R12']*(1-t)))+.001
    comparator=.0055
    multiplier=.3 # AD633A full-temperature 3% of 10 V FS; do NOT use 3% of reading.
    # For fixed VI=P, the negative current offset increases latest-trip power
    # with V. The negative voltage offset increases it as I rises. Use both
    # separate maxima V<=30, I<=5 for a conservative uniform lower bound:
    # output >= (kv*ki*P - kv*30*io - ki*5*vo)/10 - multiplier.
    pmax=(10*(th+comparator+multiplier)+kv*30*io+ki*5*vo)/(kv*ki)
    divider_min=r['R14']*(1-t)/(r['R13']*(1+t)+r['R14']*(1-t))
    imax=((2.5*(1+ref)+comparator)/divider_min+io)/ki
    nominal=transfer(20,1,1);k=nominal['power_signal_V']/40
    return dict(status='VERIFIED_STATIC_ARITHMETIC_WITH_UNQUALIFIED_ASSUMPTIONS',
        nominal_power_trip_W=nominal['power_threshold_V']/k,
        conditional_latest_power_trip_W=pmax,conditional_latest_current_trip_A=imax,
        nominal_current_trip_A=2.5/(transfer(0,1,0)['current_signal_V']*r['R14']/(r['R13']+r['R14'])),
        assumptions=dict(resistors_total_fraction=t,reference_total_fraction=ref,shunts_total_fraction=shunt,
            temperature_C=[-40,85],voltage_domain_V=[0,30],current_domain_A=[0,5],
            multiplier_total_error_V=multiplier,comparator_offset_V=comparator,
            current_signal_negative_offset_V=io,voltage_signal_negative_offset_V=vo,
            supplies_V=[-15,15],external_reference_V=2.5),
        native_monitor_present=True,load_harness_integrated=False,
        qualified_total_current_cap=False,qualified_100W_cutoff=False,
        fabrication_released=False,energized_operation_authorized=False,
        exclusions=['Supply/reference absence, brownout and startup validity',
            'Open/short Kelvin leads and ground mismatch',
            'Component faults, reverse input and external input protection',
            'Transient overload energy, response time and MOSFET SOA',
            'Shunt self-heating, exact parts, board parasitics and calibration'])


def main():
    result=bounds()
    result['source_sha256']=hashlib.sha256((ROOT/'load_monitor_source.py').read_bytes()).hexdigest()
    result['schematic_sha256']=hashlib.sha256((ROOT/'electronics/load_monitor/load_monitor.kicad_sch').read_bytes()).hexdigest()
    (ROOT/'load-monitor-audit.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))


if __name__=='__main__':main()
