"""Physical encoder/OLED link. HMI is never an electrical safety controller."""
import json,re,threading,secrets,time
from workstation import Rejected

class PanelNavigator:
    FIELDS=('MODE','INSTRUMENT','FUNCTION','RANGE','WORKFLOW')
    WORKFLOW=('PROCEED','SKIP','RETEST','PREVIOUS','MANUAL_OVERRIDE','SUGGEST_ALTERNATIVE','AI_MODE')
    def __init__(self,session):self.session=session;self.field=0;self.draft=None;self.revision=None;self.plan_revision=None;self.message='';self.direct_fields=('INSTRUMENT','FUNCTION','RANGE','WORKFLOW')
    def values(self,state):
        c=state['controls'];setting=c['setting'] or {'instrument':'meter','function':state['mode'],'requested_range':'AUTO'}
        item=self.draft or {'MODE':c['operating_mode'],'INSTRUMENT':setting['instrument'],'FUNCTION':setting['function'],'RANGE':setting['requested_range'],'WORKFLOW':'PROCEED'}
        return dict(item)
    def handle(self,event,request_id):
        with self.session.lock:
            state=self.session.state();revision=state['controls']['revision']
            if event['revision']!=revision:
                self.draft=None;self.message='State changed; retry';return False
            kind=event['kind'];delta=event.get('delta',0)
            if kind in ('DIRECT_ADJUST','DIRECT_APPLY'):
                field=event.get('field')
                if 'encoder' in event:
                    index=event['encoder']
                    if type(index) is not int or not 0<=index<4:raise Rejected('Unknown physical encoder index')
                    field=self.direct_fields[index]
                if field not in self.FIELDS:raise Rejected('Unknown direct knob field')
                self.field=self.FIELDS.index(field);kind='ADJUST' if kind=='DIRECT_ADJUST' else 'APPLY'
            if kind in ('NAV','ADJUST') and (type(delta) is not int or delta not in (-1,1)):raise Rejected('Invalid detent')
            if kind=='NAV':self.field=(self.field+delta)%len(self.FIELDS);return True
            if kind=='FIELD_NEXT':self.field=(self.field+1)%len(self.FIELDS);return True
            if kind=='ADJUST':
                draft=self.values(state);self.revision=revision if self.draft is None else self.revision
                self.plan_revision=event.get('plan_revision',state.get('sequence',{}).get('revision',0)) if self.draft is None else self.plan_revision
                field=self.FIELDS[self.field];c=state['controls']
                if field=='MODE':options=['AI','MANUAL']
                elif field=='WORKFLOW':options=list(self.WORKFLOW)
                elif field=='INSTRUMENT':options=[i['id'] for i in c['instruments']]
                elif field=='FUNCTION':options=next(i['functions'] for i in c['instruments'] if i['id']==draft['INSTRUMENT'])
                else:options=['AUTO',*c['ranges'].get(draft['FUNCTION'],[])]
                if not options:self.message='No connected function';return False
                index=options.index(draft[field]) if draft[field] in options else 0
                draft[field]=options[(index+delta)%len(options)]
                if field in ('FUNCTION','INSTRUMENT'):draft['RANGE']='AUTO'
                self.draft=draft;self.message='Draft; press to apply';return True
            if kind=='APPLY':
                draft=self.values(state);command={'request_id':request_id,'expected_revision':self.revision if self.draft is not None else revision}
                if self.FIELDS[self.field]=='WORKFLOW':
                    if draft['WORKFLOW']=='AI_MODE':
                        command.update(action='MODE',mode='AI');ok=self.session.control_request(command,origin='PANEL')
                    else:
                        if 'plan_revision' not in event:raise Rejected('Workflow actions require the displayed plan revision')
                        command.update(action=draft['WORKFLOW'],expected_plan_revision=self.plan_revision if self.draft is not None else event['plan_revision'])
                        ok=self.session.expert_request(command,origin='PANEL')
                    self.message='Applied' if ok else self.session.error;self.draft=None;self.revision=None;self.plan_revision=None;return ok
                elif self.FIELDS[self.field]=='MODE':command.update(action='MODE',mode=draft['MODE'])
                else:command.update(action='SELECT',instrument=draft['INSTRUMENT'],function=draft['FUNCTION'],range=draft['RANGE'])
                ok=self.session.control_request(command,origin='PANEL')
                self.message='Applied' if ok else self.session.error
                self.draft=None;self.revision=None;return ok
            raise Rejected('Unknown panel event')
    def draft_line(self):
        state=self.session.state();v=self.values(state)
        value=v[self.FIELDS[self.field]]
        if self.FIELDS[self.field]=='WORKFLOW':value={'SUGGEST_ALTERNATIVE':'ALT TEST','MANUAL_OVERRIDE':'MANUAL','AI_MODE':'AI MODE'}.get(value,value)
        return ('?' if self.draft is not None else '')+self.FIELDS[self.field]+':'+str(value)

class PanelProtocol:
    def __init__(self,session):
        self.session=session;self.navigator=PanelNavigator(session);self.boot=None;self.last_event=-1;self.frame=0;self.host=secrets.token_hex(8);self.last_ack=0
    def accept(self,line):
        if len(line)>2048:raise Rejected('Panel frame too long')
        if line.startswith('HMI:HELLO '):
            boot=line[10:].strip()
            if not re.fullmatch('[0-9A-Fa-f]{8,32}',boot):raise Rejected('Invalid boot nonce')
            if self.boot!=boot:
                fields=self.navigator.direct_fields
                self.boot=boot;self.last_event=-1;self.frame=0;self.last_ack=0
                self.navigator=PanelNavigator(self.session)
                self.navigator.direct_fields=fields
            return self.snapshot()
        if self.boot is None:raise Rejected('Panel handshake required')
        if line.startswith('HMI:ACK '):
            value=int(line[8:]);
            if not self.last_ack<=value<=self.frame:raise Rejected('Invalid display acknowledgement')
            self.last_ack=value;return None
        if not line.startswith('HMI:EVT '):raise Rejected('Unexpected controller line')
        event=json.loads(line[8:],parse_constant=lambda _:(_ for _ in ()).throw(ValueError('Nonfinite JSON')))
        if set(event)-{'boot','seq','revision','plan_revision','kind','delta','field','encoder'} or event.get('boot')!=self.boot:raise Rejected('Invalid panel event identity')
        seq=event.get('seq');rev=event.get('revision')
        if type(seq) is not int or seq<0 or type(rev) is not int or rev<0:raise Rejected('Integer event sequence/revision required')
        if seq<=self.last_event:return self.snapshot()
        self.last_event=seq
        self.navigator.handle(event,self.boot+':'+str(seq))
        return self.snapshot()
    def snapshot(self):
        if self.boot is None:return None
        s=self.session.state();self.frame+=1
        lines=s['controls']['oled_lines'][:5]+[self.navigator.draft_line()]
        if s['controls']['reason']:
            lines[-1]='BLOCK: '+s['controls']['reason']
        elif self.navigator.message and self.navigator.message not in ('Applied','Draft; press to apply'):
            lines[-1]='BLOCK: '+self.navigator.message
        payload={'boot':self.boot,'host':self.host,'frame':self.frame,'revision':s['controls']['revision'],
                 'plan_revision':s.get('sequence',{}).get('revision',0),
                 'lines':[''.join(c if 32<=ord(c)<127 else '?' for c in line)[:21] for line in lines]}
        return 'HMI:STATE '+json.dumps(payload,separators=(',',':'))+'\n'

class SerialPanelWorker:
    """One reader/writer owns the HMI stream. Qualified adapters own measurement streams."""
    def __init__(self,session,port,*,commissioned_link=False):
        if not commissioned_link:raise PermissionError('HMI USB link/grounding not commissioned')
        import serial
        self.port=serial.Serial(port,115200,timeout=.05,write_timeout=.2)
        self.protocol=PanelProtocol(session);self.stop_event=threading.Event();self.error=None
    def run(self):
        buffer=bytearray();next_snapshot=0
        try:
            self.port.write(b'HMI:HELLO?\n')
            while not self.stop_event.is_set():
                data=self.port.read(1)
                if data:
                    if data==b'\n':
                        try:reply=self.protocol.accept(buffer.decode('ascii').rstrip('\r'))
                        finally:buffer.clear()
                        if reply:self.port.write(reply.encode('ascii'))
                    else:
                        buffer.extend(data)
                        if len(buffer)>2048:raise Rejected('Controller line exceeded frame limit')
                if time.monotonic()>=next_snapshot:
                    reply=self.protocol.snapshot()
                    if reply:self.port.write(reply.encode('ascii'))
                    next_snapshot=time.monotonic()+.1
        except Exception as exc:
            self.error=str(exc)
            self.protocol.session.stop() # Cancels software; independent hardware must trip locally too.
        finally:self.port.close()
    def stop(self):self.stop_event.set()
