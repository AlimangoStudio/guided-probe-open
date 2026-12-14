"""Offline car observations using shared learning/sequence controls, not probe plans."""
from dataclasses import dataclass
import copy,json
from pathlib import Path
from car_offline import CarOfflineTransport,PID_SERVICES
from car_decode import decode_response,negative_response
from learning import validate_why
from planning import Sequence
from workstation import Rejected


class CarAdapter:
    def __init__(self,transport):
        if type(transport) is not CarOfflineTransport:raise PermissionError('Only the Stage 0 fake car link exists')
        self.transport=transport;self.supported={};self.epoch=transport.epoch
    def _revoke(self,scope,source,pid):
        known=self.supported.setdefault(scope,{}).setdefault(source,set())
        if pid==0:known.clear()
        # Later blocks depend on this block's continuation bit. Revoke descendants
        # too, then require discovery again rather than retaining unreachable PIDs.
        else:known.difference_update(range(pid+1,257))
        return known
    def query(self,service,pid=None,freeze_frame=None):
        # Support is kept per service (and per freeze frame) and per responder.
        # Only PID 00 of each scope may be asked unprompted; later bitmap blocks
        # and every data PID need support that a responder in that scope reported.
        gated=service in PID_SERVICES;scope=(service,freeze_frame);block=gated and pid in range(0,225,32)
        if gated and pid!=0 and not any(pid in values for values in self.supported.get(scope,{}).values()):
            raise PermissionError('PID has not been reported supported by a responding ECU')
        if block:
            # Revoke even silent responders and failed refreshes before dispatch.
            for name in list(self.supported.get(scope,{})):self._revoke(scope,name,pid)
        reply=self.transport.call('OBD',service=service,pid=pid,freeze_frame=freeze_frame)
        rows=[]
        for source in reply['responses']:
            raw=bytes.fromhex(source['raw_hex']);name=source['source']
            row=negative_response(service,raw)
            if row is not None:
                # A refusal is an observation. A refused support refresh revokes that block.
                row['pid']=pid
                if block:self._revoke(scope,name,pid)
            else:
                if gated and pid!=0 and pid not in self.supported.get(scope,{}).get(name,set()):
                    self.transport.close();raise Rejected('Responder did not advertise this PID')
                # Revoke before decoding so a malformed refresh cannot leave stale support.
                known=self._revoke(scope,name,pid) if block else None
                row=decode_response(service,pid,raw)
                if block:known.update(row['value'])
            row.update(source=name,rx_seq=source['rx_seq'],t_monotonic_s=source['t_monotonic_s'],
                       response_pending_seen=source.get('response_pending_seen',0),
                       connection_epoch=self.epoch,verification='SIMULATED',current_evidence=True)
            rows.append(row)
        return rows
    def battery_voltage(self):return self.transport.call('VBAT')


@dataclass(frozen=True)
class CarStep:
    id:str
    test_name:str
    why_this_test:str
    service:int
    pid:int|None=None
    freeze_frame:int|None=None
    within:str|None=None
    outside:str|None=None
    requires:tuple[str,...]=()


class ObservationSequence(Sequence):
    def record_observation(self,key,rows):
        # An observation is not WITHIN_EXPECTED or a confirmed component fault.
        self.results[key]={'interpretation':'OBSERVED','value':copy.deepcopy(rows),
                           'verification':'SIMULATED','revision':self.revision}
        self.skipped.discard(key);self.revision+=1
        self.recalculate(preferred=self.steps[key].within)
    def next_for(self,key):
        return self.steps[key].within if key in self.results else None


class CarSession:
    def __init__(self,steps,adapter,journal=None):
        if not steps or len({s.id for s in steps})!=len(steps):raise Rejected('Unique car steps required')
        for step in steps:
            validate_why(step.why_this_test)
            if not step.test_name or step.within!=step.outside:raise Rejected('Car observation branches must not imply pass/fail')
        self.sequence=ObservationSequence({s.id:s for s in steps});self.adapter=adapter
        self.journal=Path(journal) if journal else None;self.history=[];self.mode='AI'
    def _append(self,entry):
        if self.journal:
            self.journal.parent.mkdir(parents=True,exist_ok=True)
            try:
                with self.journal.open('a',encoding='utf-8') as file:file.write(json.dumps(entry,allow_nan=False)+'\n')
            except OSError:self.adapter.transport.close();raise
    def _record(self,step,rows,consent):
        if type(consent) is not bool:raise Rejected('Explicit identifier consent boolean required')
        entry={'step':step.id,'why_this_test':step.why_this_test,'operating_mode':self.mode,
               'interpretation':'OBSERVED','verification':'SIMULATED','current_evidence':True,
               'diagnosis':None,'responses':copy.deepcopy(rows)}
        # All vehicle-information replies are redacted from history and journal
        # by default; the direct adapter response may be shown transiently.
        if step.service==9 and not consent:
            for row in entry['responses']:
                row['raw_hex']=None;row['value']=None;row['identifier_redacted']=True
        self._append(entry)
        self.history.append(entry);return entry
    def proceed(self,key=None,*,save_vehicle_identifiers=False):
        if type(save_vehicle_identifiers) is not bool:raise Rejected('Explicit identifier consent boolean required')
        key=key or self.sequence.recommended
        if self.mode!='AI' or not self.sequence.available(key):raise Rejected('Unavailable or manual car step')
        step=self.sequence.steps[key];rows=self.adapter.query(step.service,step.pid,step.freeze_frame)
        entry=self._record(step,rows,save_vehicle_identifiers)
        self.sequence.record_observation(key,entry['responses']);return entry
    def action(self,action,key):
        if action not in ('SKIP','RETEST','PREVIOUS','MANUAL_OVERRIDE','SUGGEST_ALTERNATIVE'):raise Rejected('Unsupported car navigation')
        if action=='SUGGEST_ALTERNATIVE':return self.sequence.snapshot()['alternatives']
        event=self.sequence.revise('MODIFY' if action=='MANUAL_OVERRIDE' else action,key,
                                  preferred=key if action in ('RETEST','PREVIOUS') else None)
        self._append({'event':'NAVIGATION',**event})
        for row in self.history:
            if row['step'] in event['invalidated']:row['current_evidence']=False
        if action=='MANUAL_OVERRIDE':self.mode='MANUAL'
        return event
    def manual_read(self,service,pid,why_this_test,*,freeze_frame=None,save_vehicle_identifiers=False):
        if type(save_vehicle_identifiers) is not bool:raise Rejected('Explicit identifier consent boolean required')
        if self.mode!='MANUAL':raise Rejected('Explicit manual override required')
        validate_why(why_this_test)
        rows=self.adapter.query(service,pid,freeze_frame)
        step=CarStep('manual','Manual car observation',why_this_test,service,pid,freeze_frame)
        return self._record(step,rows,save_vehicle_identifiers)


def replay_car_journal(path):
    """Fold invalidation events into observations; never reconnect or issue a request."""
    with Path(path).open('rb') as file:raw=file.read(4*1024*1024+1)
    if len(raw)>4*1024*1024 or (raw and not raw.endswith(b'\n')):raise ValueError('Oversized/truncated car journal')
    history=[]
    for line in raw.decode('utf-8').splitlines():
        if len(line)>65536:raise ValueError('Oversized journal entry')
        row=json.loads(line,parse_constant=lambda _:(_ for _ in ()).throw(ValueError('Nonfinite journal')))
        if type(row) is not dict:raise ValueError('Invalid journal entry')
        if row.get('event')=='NAVIGATION':
            if type(row.get('invalidated')) is not list:raise ValueError('Missing invalidation evidence')
            for old in history:
                if old['step'] in row['invalidated']:old['current_evidence']=False
        elif row.get('interpretation')=='OBSERVED' and row.get('verification')=='SIMULATED' and type(row.get('step')) is str:
            row['current_evidence']=True;history.append(row)
        else:raise ValueError('Unrecognized journal evidence')
    return history
