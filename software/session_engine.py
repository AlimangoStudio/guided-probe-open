"""Automatic progression over evidence-bound plans; AI cannot bypass admission."""
from dataclasses import dataclass, asdict
from pathlib import Path
import time, math,json,threading,functools,xml.etree.ElementTree as ET
from workstation import ProbePlan, Point, Rejected, StableWindow, admit, record_measurement, overlay_svg, Reading, Capabilities
from learning import validate_step,metadata,validate_why
from control_model import ControlAuthority
from planning import Sequence
from collections import OrderedDict

def synchronized(method):
    @functools.wraps(method)
    def call(self,*args,**kwargs):
        with self.lock:return method(self,*args,**kwargs)
    return call

@dataclass(frozen=True)
class Step:
    id:str
    plan:ProbePlan
    why_this_test:str
    test_name:str
    power_state:str
    within:str|None=None
    outside:str|None=None
    instruction:str='Place probes on the indicated points.'
    details:str=''
    instrument_id:str='meter'
    requested_range:str|float='AUTO'
    requires:tuple[str,...]=()
    overload_within:bool=False # manual mode: an OL screen is the expected answer

TYPED_MODES=('CONT','RES','DIOD','VOLT:DC')

class HandHeldMeter:
    """Placeholder for manual mode: the person reads the meter and types the result.

    It exposes no functions, so nothing can be configured or switched through it.
    """
    capabilities=Capabilities('HAND_HELD_METER_TYPED_BY_USER',frozenset())
    def abort(self):pass

class Session:
    def __init__(self,steps,photo,width,height,instrument,records,*,clock=time.monotonic):
        self.lock=threading.RLock()
        if not steps or len({s.id for s in steps})!=len(steps):raise Rejected('Unique nonempty steps required')
        self.steps={s.id:s for s in steps};self.first=steps[0].id
        self.photo=Path(photo);self.width=width;self.height=height
        self.instrument=instrument;self.records=Path(records);self.clock=clock
        self.current=None;self.status='READY';self.error=None;self.value=None;self.history=[];self.window=None
        self.visits=0;self.max_visits=100;self.residual=None
        self.control=ControlAuthority(instrument,clock=clock)
        self.manual_recorded=None
        self.navigation=[];self.expert_requests=OrderedDict();self.expert_reason=None
        for s in steps:
            validate_step(s)
            overlay_svg(self.photo,s.plan,width,height) # refuses altered pixels, hash, dimensions or unverified points
            for nxt in (s.within,s.outside):
                if nxt is not None and nxt not in self.steps:raise Rejected('Missing branch target')
        self.sequence=Sequence(self.steps)
        self.review_photo=None;self.review_asset=None
        self.power_telemetry=None;self._power_sequences={};self._power_contexts={}
    @synchronized
    def record_power_pair(self,context,supply,meter):
        """Adapter ingestion only; no output control and no diagnostic progression.

        Qualified adapters must stamp host acquisition windows, bind both samples
        to the actual source transition and declare measurement provenance.
        No HTTP endpoint accepts these qualification assertions from the UI.
        """
        from power_telemetry import correlate
        step=self.steps[self.current or self.first]
        if (self.review_photo is not None or self.status not in ('MEASURING','MANUAL_MEASURING')
                or not self.linked_step() or step.power_state!='LOW_VOLTAGE_POWERED'
                or self.control.setting is None or self.control.setting.function!='VOLT:DC'):
            raise Rejected('Power telemetry requires an active admitted powered voltage test')
        if (context.test_id!=step.id or context.plan_revision!=self.sequence.revision
                or context.control_revision!=self.control.revision or meter.target!=step.plan.target):
            raise Rejected('Power telemetry does not match the active test, target and revisions')
        if supply.simulated!=step.plan.simulated or meter.simulated!=step.plan.simulated:
            raise Rejected('Telemetry provenance differs from the active diagnostic plan')
        known=self._power_contexts.get(context.power_epoch)
        if known is not None and known!=context:
            raise Rejected('Source transition identity reused for a different command context')
        if self.power_telemetry is not None and context.commanded_at<self.power_telemetry['context']['commanded_at']:
            raise Rejected('Earlier source context cannot replace newer telemetry')
        keys=[(r.instrument,r.boot_id) for r in (supply,meter)]
        for key,r in zip(keys,(supply,meter)):
            if r.seq<=self._power_sequences.get(key,-1):raise Rejected('Repeated or out-of-order telemetry sample')
        entry=correlate(context,supply,meter,now=self.clock())
        path=self.records.with_name(self.records.stem+'.power.jsonl')
        path.parent.mkdir(parents=True,exist_ok=True)
        with path.open('a',encoding='utf-8') as stream:stream.write(json.dumps(entry,allow_nan=False)+'\n')
        for key,r in zip(keys,(supply,meter)):self._power_sequences[key]=r.seq
        self._power_contexts[context.power_epoch]=context
        while len(self._power_sequences)>128:self._power_sequences.pop(next(iter(self._power_sequences)))
        self.power_telemetry=entry
        return entry
    def _enter(self,key,origin=None):
        if not self.sequence.available(key):raise Rejected('Test prerequisites are missing, skipped or invalidated')
        self.visits+=1
        if self.visits>self.max_visits:raise Rejected('Progression limit reached')
        step=self.steps[key]
        validate_step(step)
        overlay_svg(self.photo,step.plan,self.width,self.height)
        self.control.clock=self.clock
        self.control.configure(step.plan,step.power_state,origin=origin or ('AI' if self.control.mode=='AI' else 'WINDOWS'),instrument_id=step.instrument_id,requested_range=step.requested_range,residual=self.residual)
        self.current=key;self.value=None
        if not self.navigation or self.navigation[-1]!=key:self.navigation.append(key)
        self.window=StableWindow(step.plan.target,step.plan.mode,simulated=step.plan.simulated)
        self.status='MEASURING' if self.control.mode=='AI' else 'MANUAL_MEASURING'
    @synchronized
    def start(self):
        if self.review_photo is not None:raise Rejected('Imported photograph needs a verified diagnostic plan')
        if self.control.mode!='AI' or self.status not in ('READY','AI_PAUSED'):raise Rejected('Start requires AI mode in READY or explicitly paused state')
        try:self._enter(self.current or self.first)
        except Exception as exc:self.fail(exc)
    def fail(self,exc):
        self.status='BLOCKED';self.error=str(exc)
        self.control.abort()
    @synchronized
    def stop(self):
        self.status='STOPPED';self.control.abort();self.control.revision+=1
    @synchronized
    def control_request(self,command,*,origin='WINDOWS'):
        step=self.steps[self.current or self.first]
        self.control.clock=self.clock
        try:
            if self.review_photo is not None:raise Rejected('Imported photo has no admitted diagnostic workflow')
            validate_step(step)
            changed=self.control.request(command,origin=origin,plan=step.plan,power_state=step.power_state,residual=self.residual)
            if not changed:return True
            self._revision_event(self.sequence.revise('MODIFY',self.current or self.first,preferred=self.current or self.first))
            self.error=None;self.value=None;self.window=None;self.manual_recorded=None
            if command['action']=='MODE':
                self.status='MANUAL_READY' if self.control.mode=='MANUAL' else 'AI_PAUSED'
            else:
                self.current=self.current or self.first
                p=self.control.plan
                self.window=StableWindow(p.target,p.mode,simulated=p.simulated)
                self.status='MANUAL_MEASURING'
            return True
        except Exception as exc:
            self.error=str(exc)
            if self.control.phase=='BLOCKED':self.status='BLOCKED'
            return False
    def _revision_event(self,event):
        self.residual=None
        self.events_path=self.records.with_name(self.records.stem+'.events.jsonl')
        self.events_path.parent.mkdir(parents=True,exist_ok=True)
        with self.events_path.open('a',encoding='utf-8') as stream:
            stream.write(json.dumps({'record_kind':'EXPERT_SEQUENCE_EVENT',**event},allow_nan=False)+'\n')
    @synchronized
    def expert_request(self,command,*,origin='WINDOWS'):
        try:
            if origin not in ('WINDOWS','PANEL'):raise Rejected('Expert controls belong to the technician')
            if self.review_photo is not None:raise Rejected('Imported photo needs verified test points before expert progression')
            allowed={'request_id','expected_revision','expected_plan_revision','action','step_id'}
            if not isinstance(command,dict) or set(command)-allowed:raise Rejected('Unexpected expert command fields')
            rid=command.get('request_id')
            if not isinstance(rid,str) or not 1<=len(rid)<=80:raise Rejected('Bounded expert request identity required')
            if rid in self.expert_requests:
                if self.expert_requests[rid]!=command:raise Rejected('Expert request identity reused')
                return True
            if type(command.get('expected_revision')) is not int or command['expected_revision']!=self.control.revision:
                raise Rejected('Stale instrument revision; refresh before expert action')
            if type(command.get('expected_plan_revision')) is not int or command['expected_plan_revision']!=self.sequence.revision:
                raise Rejected('Stale sequence revision; refresh before expert action')
            action=command.get('action');target=command.get('step_id') or self.current or self.sequence.recommended or self.first
            if target not in self.steps:raise Rejected('Unknown expert test target')
            if action not in ('PROCEED','SKIP','RETEST','PREVIOUS','MANUAL_OVERRIDE','SUGGEST_ALTERNATIVE'):
                raise Rejected('Unsupported expert action')
            if action=='PROCEED':
                if target in self.sequence.results:
                    target=self.sequence.next_for(target)
                if target is None:raise Rejected('No next test is justified by current evidence')
                if not self.sequence.available(target):raise Rejected('Cannot bypass missing/skipped diagnostic prerequisites')
                self.control.abort();self.window=None;self.residual=None
                self._enter(target,origin=origin if self.control.mode=='MANUAL' else 'AI')
            else:
                self.control.abort();self.window=None;self.value=None;self.residual=None;self.control.revision+=1
                if action=='PREVIOUS':
                    earlier=[k for k in self.navigation if k!=(self.current or self.first)]
                    if not earlier:raise Rejected('No previous visited test')
                    target=earlier[-1]
                    self._revision_event(self.sequence.revise('PREVIOUS',target,preferred=target));self.current=target
                    self.status='AI_PAUSED' if self.control.mode=='AI' else 'MANUAL_READY'
                elif action=='SKIP':
                    self._revision_event(self.sequence.revise('SKIP',target))
                    if self.sequence.recommended is not None:self.current=self.sequence.recommended
                    self.status='AI_PAUSED' if self.sequence.recommended is not None and self.control.mode=='AI' else 'EXPERT_REVIEW_REQUIRED'
                elif action=='RETEST':
                    self._revision_event(self.sequence.revise('RETEST',target,preferred=target));self.current=target
                    self._enter(target,origin=origin if self.control.mode=='MANUAL' else 'AI')
                elif action=='MANUAL_OVERRIDE':
                    self.control.mode='MANUAL';self.control.last_origin=origin
                    self._revision_event(self.sequence.revise('MODIFY',target,preferred=target));self.status='MANUAL_READY'
                else:
                    self._revision_event(self.sequence.revise('SUGGEST_ALTERNATIVE',target))
                    self.status='EXPERT_REVIEW_REQUIRED'
            self.error=None;self.expert_reason=None;self.expert_requests[rid]=dict(command)
            while len(self.expert_requests)>128:self.expert_requests.popitem(last=False)
            return True
        except Exception as exc:
            self.error=str(exc);self.expert_reason=str(exc)
            if self.window is None:self.status='EXPERT_REVIEW_REQUIRED'
            return False
    def execution(self):
        return {'operating_mode':self.control.mode,'control_revision':self.control.revision,
                'plan_revision':self.sequence.revision,'origin':self.control.last_origin,'setting':asdict(self.control.setting) if self.control.setting else None}
    def linked_step(self):
        s=self.steps[self.current or self.first];setting=self.control.setting
        return s.id not in self.sequence.skipped and (self.control.mode=='AI' or (setting is not None and setting.function==s.plan.mode and setting.instrument==s.instrument_id))
    @synchronized
    def tick(self):
        if self.status not in ('MEASURING','MANUAL_MEASURING'):return
        try:
            step=self.steps[self.current];now=self.clock()
            p=step.plan if self.control.mode=='AI' else self.control.plan
            instrument=self.control.instruments[self.control.setting.instrument]
            r=instrument.read(p.target,now)
            self.value=r.value if math.isfinite(r.value) else None
            if self.control.consider_range(r):
                self.window=StableWindow(p.target,p.mode,simulated=p.simulated)
                return
            stable=self.window.push(r,now)
            if stable is None:return
            self.value=stable
            overlay_svg(self.photo,step.plan,self.width,self.height)
            if self.control.mode=='MANUAL' and self.manual_recorded is not None and abs(stable-self.manual_recorded)<=max(.01,abs(stable)*.001):return
            if self.linked_step():
                entry=record_measurement(self.records,step.plan,list(self.window.samples),stable,step_metadata=metadata(step),execution=self.execution())
            else:
                entry={'schema':2,'record_kind':'MANUAL_MEASUREMENT','verification':'SIMULATED' if p.simulated else 'UNVERIFIED_PHYSICAL',
                       'value':stable,'unit':p.unit,'readings':[asdict(r) for r in self.window.samples],
                       'source':'INSTRUMENT','execution':self.execution(),'diagnostic_step':None,'probe_points_verified':False,'interpretation':'UNASSESSED_MANUAL','diagnosis':None}
                self.records.parent.mkdir(parents=True,exist_ok=True)
                with self.records.open('a',encoding='utf-8') as stream:stream.write(json.dumps(entry,allow_nan=False)+'\n')
            self.history.append({'step':step.id if self.linked_step() else 'Manual measurement','value':stable,'unit':p.unit,'interpretation':entry['interpretation'],'simulated':p.simulated,'operating_mode':self.control.mode,'plan_revision':self.sequence.revision})
            if self.linked_step():self.sequence.record(step.id,entry)
            if self.control.mode=='MANUAL':self.manual_recorded=stable;return
            self.residual=r if step.plan.mode=='VOLT:DC' else None
            nxt=step.within if entry['interpretation']=='WITHIN_EXPECTED' else step.outside
            self.control.abort()
            if nxt is None:self.status='COMPLETE'
            else:self._enter(nxt)
        except Exception as exc:self.fail(exc)
    # Manual mode: the same steps and records, with the reading typed by the person.
    # The PC commands no instrument here, so instrument admission (admit/configure)
    # does not apply; only unpowered checks are allowed. Later an instrument adapter
    # can feed the same steps with source INSTRUMENT.
    @synchronized
    def begin_typed(self):
        if self.review_photo is not None:raise Rejected('Imported photograph needs confirmed probe points')
        if self.status!='READY':raise Rejected('Typed readings start from READY')
        for s in self.steps.values():
            validate_step(s)
            # SIMULATED: the photo guide's demo (drawn board, fixture answers); its records then say SIMULATED.
            if s.power_state not in ('UNPOWERED','SIMULATED') or s.plan.mode not in TYPED_MODES:raise Rejected('Manual typed mode allows unpowered checks only')
        self.control.abort();self.typed_seq=getattr(self,'typed_seq',0)
        self.current=self.sequence.recommended
        self.status='AWAITING_TYPED_READING' if self.current else 'COMPLETE'
    @synchronized
    def submit_typed_reading(self,step_id,value,*,overload=False):
        if self.status!='AWAITING_TYPED_READING' or step_id!=self.current:raise Rejected('Type the result for the current check')
        if not self.sequence.available(step_id):raise Rejected('Test prerequisites are missing, skipped or invalidated')
        step=self.steps[step_id];validate_step(step);p=step.plan
        overlay_svg(self.photo,p,self.width,self.height) # markers still bound to this photo
        if overload:value=None
        elif isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(value):raise Rejected('Type a number or choose OL')
        self.typed_seq+=1
        reading=Reading(self.typed_seq,p.target,p.mode,None if overload else float(value),p.unit,self.clock(),
                        status='OVERLOAD' if overload else 'OK',contact='USER_REPORTED',simulated=p.simulated)
        execution={'operating_mode':'MANUAL_TYPED','control_revision':self.control.revision,'plan_revision':self.sequence.revision,'origin':'USER','setting':None,'attempt':getattr(self,'attempt',1)}
        entry=record_measurement(self.records,p,[reading],None if overload else float(value),step_metadata=metadata(step),
                                 execution=execution,source='TYPED_BY_USER',overload_within=step.overload_within)
        self.value=entry['value']
        self.history.append({'step':step.id,'value':entry['value'],'overload':overload,'unit':p.unit,'interpretation':entry['interpretation'],
                             'simulated':p.simulated,'operating_mode':'MANUAL_TYPED','source':'TYPED_BY_USER','plan_revision':self.sequence.revision})
        self.sequence.record(step.id,entry)
        nxt=self.sequence.recommended
        if nxt is None:self.status='COMPLETE'
        else:self.current=nxt
        return entry
    @synchronized
    def retype(self,step_id):
        if self.status not in ('AWAITING_TYPED_READING','COMPLETE') or step_id not in self.steps:raise Rejected('Nothing to type again')
        self._revision_event(self.sequence.revise('RETEST',step_id,preferred=step_id))
        self.current=step_id;self.status='AWAITING_TYPED_READING'
    @synchronized
    def skip_typed(self,step_id):
        if self.status!='AWAITING_TYPED_READING' or step_id!=self.current:raise Rejected('Only the current check can be skipped')
        self._revision_event(self.sequence.revise('SKIP',step_id))
        nxt=self.sequence.recommended
        if nxt is None:self.status='COMPLETE'
        else:self.current=nxt
    @synchronized
    def state(self):
        s=self.steps[self.current or self.first]
        linked=self.linked_step()
        p=s.plan if linked or self.control.plan is None else self.control.plan
        result={'status':self.status,'error':self.error,'step':s.id,'instruction':s.instruction,
                'test_name':s.test_name if linked else 'Manual measurement','power_state':s.power_state,
                'instrument_setup':{'instrument':s.instrument_id,'function':s.plan.mode,'range':s.requested_range},
                'why_this_test':s.why_this_test if linked else None,'details':s.details if linked else '',
                'why_validation':validate_why(s.why_this_test) if linked else None,
                'target':s.plan.target,'mode':p.mode,'unit':p.unit,
                'expected':[s.plan.expected_min,s.plan.expected_max] if linked else None,'value':self.value,
                'simulated':s.plan.simulated,'history':[row|{'current_evidence':self.sequence.results.get(row['step'],{}).get('revision')==row['plan_revision']} for row in self.history],
                'instrument':self.control.instruments[self.control.setting.instrument].capabilities.identity if self.control.setting else self.instrument.capabilities.identity,'photo_sha256':s.plan.photo_sha256,
                'controls':self.control.snapshot(status=self.status,value=self.value),'diagnostic_step_active':linked,
                'sequence':self.sequence.snapshot(),'photo_review':self.review_asset}
        if self.review_asset is not None:
            result.update(test_name='Original photograph review',target='Imported original',mode='PHOTO',unit='',expected=None,value=None,
              instruction='Verify the device, board side and reference markings before defining diagnostic probe points.',
              why_this_test='Reviewing the original board image establishes component identities before selecting electrically appropriate diagnostic probe locations.',
              details=json.dumps(self.review_asset,indent=2),diagnostic_step_active=False,photo_sha256=self.review_asset['original_sha256'])
        elif s.id in self.sequence.skipped:
            result.update(test_name='Expert review required',instruction='Choose an independently justified alternative; the skipped result remains unknown.',
              why_this_test='When a diagnostic test is skipped, its missing evidence prevents dependent tests from being assumed safe.',expected=None,diagnostic_step_active=False)
        from power_telemetry import current_view
        result['power_telemetry']=current_view(self.power_telemetry,now=self.clock(),test_id=s.id,
            plan_revision=self.sequence.revision,control_revision=self.control.revision,
            active=self.status in ('MEASURING','MANUAL_MEASURING') and linked and self.review_photo is None)
        return result
    @synchronized
    def svg(self):
        if self.review_photo is not None:
            from photos import review_svg
            return review_svg(self.review_photo)
        svg=overlay_svg(self.photo,self.steps[self.current or self.first].plan,self.width,self.height)
        if self.linked_step():return svg
        root=ET.fromstring(svg)
        for node in list(root):
            if node.tag.rsplit('}',1)[-1] in ('circle','text'):root.remove(node)
        return ET.tostring(root,encoding='unicode')
    @synchronized
    def import_photo(self,data,filename='original'):
        from photos import store_original
        self.stop()
        path,manifest=store_original(data,self.records.parent/'photos',filename)
        self.review_photo=path;self.review_asset=manifest;self.status='PHOTO_REVIEW'
        return manifest

def load_steps(data):
    result=[]
    for row in data:
        p=dict(row['plan']);p['red']=Point(**p['red']);p['black']=Point(**p['black'])
        try:
            setup=row['instrument_setup']
            if setup['function']!=p['mode']:raise Rejected('Instrument setup and probe plan functions differ')
            step=Step(row['id'],ProbePlan(**p),row['why_this_test'],row['test_name'],row['power_state'],row.get('within'),row.get('outside'),row.get('instruction','Place probes on the markers.'),row.get('details',''),setup['instrument'],setup['range'],tuple(row.get('requires',())))
        except KeyError as exc:raise Rejected('Missing mandatory diagnostic step field: '+str(exc)) from exc
        validate_step(step);result.append(step)
    return result
