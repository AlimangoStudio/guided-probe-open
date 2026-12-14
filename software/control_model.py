"""One acknowledged state for AI, Windows and physical-panel requests.

This software cannot substitute for independent hardware. Physical switching is
blocked unless a qualified adapter supplies its own independent safety check.
"""
from dataclasses import dataclass,asdict,replace
from collections import OrderedDict
import math,time
from workstation import Rejected,SimulatedMeter,Reading,UNITS,admit
from measurement_math import AutoRange

RANGES={'VOLT:DC':(.3,3.,30.),'RES':(300.,3000.,30000.,300000.,3000000.),
        'CONT':(300.,),'DIOD':(3.,),'CAP':(1e-6,100e-6,.01),'ESR':(1.,10.,100.),'LOWR':(.1,1.,10.),'CLAMP':(10.,100.)}

@dataclass(frozen=True)
class Setting:
    instrument:str
    function:str
    requested_range:str|float
    effective_range:float

class ControlAuthority:
    def __init__(self,instrument,*,clock=time.monotonic,independent_guard=None):
        self.instruments={'meter':instrument};self.clock=clock;self.independent_guard=independent_guard
        self.mode='AI';self.revision=0;self.setting=None;self.phase='IDLE';self.last_origin=None;self.reason=None
        self.requests=OrderedDict();self.range_selector=None;self.plan=None;self.residual=None;self.power_state=None
    def abort(self):
        for instrument in self.instruments.values():instrument.abort()
        self.phase='OFF'
    def check(self,plan,instrument,power_state,residual):
        if plan.simulated!=(power_state=='SIMULATED'):raise Rejected('Power-state provenance differs from the measurement')
        simulated=isinstance(instrument,SimulatedMeter) and plan.simulated
        if plan.simulated and not simulated:raise Rejected('Simulation plan cannot authorize a physical instrument')
        caps=instrument.capabilities
        if simulated:
            caps=replace(caps,excitation_interlock_qualified=True)
            if power_state=='SIMULATED':
                residual=Reading(0,plan.target,'VOLT:DC',0.,'V',self.clock(),contact='VERIFIED',simulated=True)
        else:
            if self.independent_guard is None:raise Rejected('Independent hardware switching guard is not commissioned')
            # Callback belongs to the qualified hardware adapter, never a client boolean.
            if self.independent_guard(plan,power_state) is not True:
                raise Rejected('Independent electrical or thermal safety interlock denied switching')
        if power_state=='LOW_VOLTAGE_POWERED' and plan.mode not in ('VOLT:DC','CLAMP'):
            raise Rejected('Measurement excitation forbidden on an energized circuit')
        admit(plan,caps,residual,self.clock())
    def configure(self,plan,power_state,*,origin,instrument_id='meter',requested_range='AUTO',residual=None):
        if origin not in ('AI','WINDOWS','PANEL'):raise Rejected('Unknown control origin')
        if (origin=='AI')!=(self.mode=='AI'):raise Rejected('Switching owner does not match operating mode')
        if instrument_id not in self.instruments:raise Rejected('Requested instrument is not connected')
        instrument=self.instruments[instrument_id]
        if plan.mode not in RANGES:raise Rejected('Unsupported function')
        scales=RANGES[plan.mode]
        if requested_range=='AUTO':
            bound=max(abs(plan.expected_min),abs(plan.expected_max))
            selected=next((r for r in scales if bound<=r),scales[-1])
        else:
            if isinstance(requested_range,bool) or not isinstance(requested_range,(int,float)) or not math.isfinite(requested_range) or requested_range not in scales:
                raise Rejected('Unsupported measurement range')
            selected=float(requested_range)
        self.abort() # Break current acquisition before requesting hardware admission.
        try:
            self.check(plan,instrument,power_state,residual)
            if isinstance(instrument,SimulatedMeter):instrument.configure(plan.mode,selected)
            else:
                setter=getattr(instrument,'configure_range',None)
                if setter is None:raise Rejected('Adapter does not implement qualified range switching')
                setter(plan.mode,selected)
        except Exception as exc:
            self.phase='BLOCKED';self.reason=str(exc);self.revision+=1
            raise
        self.setting=Setting(instrument_id,plan.mode,requested_range,selected)
        self.plan=plan;self.residual=residual;self.power_state=power_state
        self.range_selector=AutoRange(scales,scales.index(selected));self.phase='CONFIGURED';self.last_origin=origin;self.reason=None;self.revision+=1
    def consider_range(self,reading):
        if not self.setting or self.setting.requested_range!='AUTO':return False
        before=self.range_selector.index
        try:self.range_selector.request(reading.value,overload=reading.status=='OVERRANGE',contact_valid=reading.contact=='VERIFIED')
        except OverflowError:
            self.abort();self.phase='BLOCKED';self.reason='Measurement exceeds the largest operating range';self.revision+=1
            raise Rejected(self.reason)
        if before==self.range_selector.index:return False
        value=self.range_selector.full_scales[self.range_selector.index]
        requested=self.setting
        self.configure(self.plan,self.power_state,origin=self.last_origin,instrument_id=requested.instrument,requested_range=value,residual=self.residual)
        self.setting=replace(self.setting,requested_range='AUTO')
        return True
    def request(self,command,*,origin,plan,power_state,residual=None):
        if origin not in ('WINDOWS','PANEL'):raise Rejected('External origin must be Windows or panel')
        allowed={'request_id','expected_revision','action','mode','instrument','function','range'}
        if not isinstance(command,dict) or set(command)-allowed:raise Rejected('Unexpected control fields; safety fields are not writable')
        key=(origin,command.get('request_id'));identifier=key[1]
        if not isinstance(identifier,str) or not 1<=len(identifier)<=80:raise Rejected('Bounded request ID required')
        if key in self.requests:
            if self.requests[key]!=command:raise Rejected('Request ID reused with different content')
            return False
        revision=command.get('expected_revision')
        if isinstance(revision,bool) or not isinstance(revision,int) or revision!=self.revision:raise Rejected('Stale revision; resynchronize before switching')
        action=command.get('action')
        if action=='MODE':
            mode=command.get('mode')
            if mode not in ('AI','MANUAL'):raise Rejected('Invalid operating mode')
            self.abort();self.mode=mode;self.reason=None;self.last_origin=origin;self.revision+=1
        elif action=='SELECT':
            if self.mode!='MANUAL':raise Rejected('Enter manual mode before overriding the AI recommendation')
            function=command.get('function')
            if function not in UNITS:raise Rejected('Unsupported function')
            manual=replace(plan,mode=function,unit=UNITS[function])
            self.configure(manual,power_state,origin=origin,instrument_id=command.get('instrument','meter'),requested_range=command.get('range','AUTO'),residual=residual)
        else:raise Rejected('Unsupported control action')
        self.requests[key]=dict(command)
        while len(self.requests)>128:self.requests.popitem(last=False)
        return True
    def snapshot(self,*,status=None,value=None):
        setting=asdict(self.setting) if self.setting else None
        unit=UNITS.get(setting['function'],'') if setting else ''
        lines=[self.mode+' '+(setting['instrument'] if setting else ''),setting['function'] if setting else 'No function',
               ('AUTO '+str(setting['effective_range']) if setting['requested_range']=='AUTO' else str(setting['effective_range'])) if setting else '',
               '' if value is None else f'{value:.6g} {unit}',status or self.phase,self.reason or ('rev '+str(self.revision))]
        return {'revision':self.revision,'operating_mode':self.mode,'setting':setting,'phase':self.phase,'last_origin':self.last_origin,
                'reason':self.reason,'oled_lines':[line[:21] for line in lines],
                'instruments':[{'id':key,'identity':i.capabilities.identity,'functions':sorted(i.capabilities.modes)} for key,i in self.instruments.items()],
                'ranges':{k:list(v) for k,v in RANGES.items()}}
