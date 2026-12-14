"""SI-unit host measurement estimators. No analog calibration or safety authority."""
import math
from dataclasses import dataclass

def finite(*values):
    if any(isinstance(v,bool) or not math.isfinite(v) for v in values):raise ValueError('Finite numbers required')

def resistance(voltage,current,lead_ohm=0):
    finite(voltage,current,lead_ohm)
    if current<=0 or lead_ohm<0:raise ValueError('Positive excitation and nonnegative lead correction required')
    value=voltage/current-lead_ohm
    if value<0:raise ValueError('Below calibrated zero; do not clamp to a false zero')
    return value

def capacitance_constant_current(t1,v1,t2,v2,current,leakage_current=0):
    finite(t1,v1,t2,v2,current,leakage_current)
    if t2<=t1 or v2<=v1 or leakage_current<0 or current<=leakage_current:
        raise ValueError('Invalid charging segment or leakage')
    return (current-leakage_current)*(t2-t1)/(v2-v1)

def esr_complex(voltage_real,voltage_imag,current_real,current_imag,fixture_real=0,fixture_imag=0):
    finite(voltage_real,voltage_imag,current_real,current_imag,fixture_real,fixture_imag)
    current=complex(current_real,current_imag)
    if abs(current)==0:raise ValueError('No excitation current')
    impedance=complex(voltage_real,voltage_imag)/current-complex(fixture_real,fixture_imag)
    if impedance.real<0:raise ValueError('Negative ESR: calibration/phase/fixture invalid')
    return {'ESR_ohm':impedance.real,'reactance_ohm':impedance.imag,
            'interpretation':'IN_CIRCUIT_EQUIVALENT; parallel components can mask the capacitor'}

@dataclass
class AutoRange:
    """PC-side hysteresis. Returned requests still require hardware admission."""
    full_scales:tuple
    index:int=0
    down_count:int=0
    def __post_init__(self):
        if not self.full_scales or any(isinstance(v,bool) or not math.isfinite(v) or v<=0 for v in self.full_scales):raise ValueError('Invalid ranges')
        if tuple(sorted(set(self.full_scales)))!=self.full_scales:raise ValueError('Ranges must increase')
        if not 0<=self.index<len(self.full_scales):raise ValueError('Invalid initial range')
    def request(self,value,*,overload=False,contact_valid=True):
        finite(value)
        if not contact_valid:self.down_count=0;return self.index
        magnitude=abs(value)
        if overload or magnitude>.9*self.full_scales[self.index]:
            self.down_count=0
            if self.index==len(self.full_scales)-1:
                if overload or magnitude>self.full_scales[self.index]:raise OverflowError('Operating range exceeded')
                return self.index
            self.index+=1
        elif self.index>0 and magnitude<.7*self.full_scales[self.index-1]:
            self.down_count+=1
            if self.down_count>=3:self.index-=1;self.down_count=0
        else:self.down_count=0
        return self.index
