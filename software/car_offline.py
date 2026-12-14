"""Stage 0 fake car-module endpoint; no hardware/network/Bluetooth driver exists.

The tier/allow-list model is not ESP32 firmware enforcement or a safety permit.
Requests never leave this process. Wire services/timing remain a draft profile.
"""
from dataclasses import dataclass
import json,math,time,uuid,threading
from collections import deque
from car_isotp import CaptureAssembler,fixture_frames
from transports import TransportFault

READ_SERVICES=frozenset((1,2,3,6,7,9,10))
PID_SERVICES=frozenset((1,2,6,9))
NEGATIVE_RESPONSE=0x7F
RESPONSE_PENDING=0x78
MAX_RESPONSE_PENDING=3
MAX_FIXTURE_REPLIES=5


def request_payload(service,pid=None,freeze_frame=None):
    if type(service) is not int or service not in READ_SERVICES:raise PermissionError('Service is not in the read profile')
    data=[service]
    if service in PID_SERVICES:
        if type(pid) is not int or not 0<=pid<=255:raise ValueError('One-byte PID required')
        data.append(pid)
    elif pid is not None:raise ValueError('This service has no PID field')
    if service==2:
        if type(freeze_frame) is not int or not 0<=freeze_frame<=255:raise ValueError('Freeze-frame number required')
        data.append(freeze_frame)
    elif freeze_frame is not None:raise ValueError('Unexpected freeze-frame field')
    return bytes(data)


def parse_json(raw):
    if type(raw) is not bytes or not 1<=len(raw)<=4096:raise ValueError('Bounded JSON frame required')
    def pairs(rows):
        result={}
        for key,value in rows:
            if key in result:raise ValueError('Duplicate JSON field')
            result[key]=value
        return result
    try:
        data=json.loads(raw.decode('utf-8'),object_pairs_hook=pairs,
            parse_constant=lambda _:(_ for _ in ()).throw(ValueError('Nonfinite JSON')))
    except (UnicodeError,RecursionError) as exc:raise ValueError('Invalid JSON frame') from exc
    if type(data) is not dict:raise ValueError('JSON object required')
    return data


@dataclass
class FakeECU:
    responses:dict
    def reply(self,payload):
        result=self.responses.get(payload)
        if result is None:return []
        # One reply, or a short ordered tuple (response-pending replies then a final one).
        if type(result) is bytes:result=(result,)
        if type(result) is not tuple or not 1<=len(result)<=MAX_FIXTURE_REPLIES or any(type(item) is not bytes for item in result):
            raise TransportFault('Invalid fake ECU response fixture')
        return [frame for item in result for frame in fixture_frames(item)]


class FakeCarModule:
    LEASE_SECONDS=.5
    MIN_REQUEST_INTERVAL=.1
    def __init__(self,ecus,*,clock=time.monotonic,flow_control=True):
        if type(ecus) is not dict or not ecus or len(ecus)>8 or any(type(k) is not str or not k.startswith('SIM_') or len(k)>64 or type(v) is not FakeECU for k,v in ecus.items()):
            raise ValueError('Only explicitly synthetic ECU fixtures are supported')
        if type(flow_control) is not bool:raise ValueError('Flow-control fixture setting requires a boolean')
        self.ecus=ecus;self.clock=clock;self.lock=threading.RLock();self.events=deque(maxlen=256)
        self.tier=0;self.ask=False;self.link=False;self.bitrate=None;self.frames_seen=0;self.classical=False
        self.fd=False;self.errors=0;self.bus_off=False;self.fault=False;self.deadline=None;self.nonce=None
        self.last_heart=0;self.last_rpc=0;self.epoch=None;self.last_time=None;self.last_request=None
        self.busy=False;self.capture=False;self.tx_requests=0;self.rx_frames=0;self.event_seq=0
        self.assembler=CaptureAssembler();self.flow_control=flow_control;self.tx_flow_controls=0

    def disarm(self):
        self.tier=0;self.nonce=None;self.deadline=None;self.assembler.clear()

    def now(self):
        now=self.clock()
        if type(now) not in (int,float) or not math.isfinite(now) or now<0 or (self.last_time is not None and now<self.last_time):
            self.disarm();raise TransportFault('Invalid/backward module clock')
        self.last_time=now
        if self.deadline is not None and now>=self.deadline:self.disarm()
        if not self.link or not self.ask or self.fault or self.fd or self.bus_off:self.tier=0
        return now

    def connect(self):
        self.disarm();self.link=True;self.epoch=uuid.uuid4().hex;self.last_rpc=0;return self.epoch

    def disconnect(self):self.link=False;self.epoch=None;self.disarm()

    def switch(self,ask):
        if type(ask) is not bool:raise ValueError('Physical switch fixture requires a boolean')
        self.ask=ask
        if not ask:self.disarm()

    def observe_bus(self,bitrate,valid_frames,*,classical=False,fd=False,errors=0,bus_off=False):
        if bitrate is not None and (type(bitrate) is not int or bitrate not in (250000,500000)):raise ValueError('Unsupported draft bitrate')
        if type(valid_frames) is not int or valid_frames<0 or type(errors) is not int or errors<0:raise ValueError('Invalid counters')
        if any(type(v) is not bool for v in (classical,fd,bus_off)):raise ValueError('Explicit bus flags required')
        changed=(self.bitrate is not None and (bitrate!=self.bitrate or classical!=self.classical))
        if fd or bus_off or errors>self.errors or changed:self.fault=True;self.disarm()
        self.bitrate=bitrate;self.frames_seen=valid_frames;self.classical=classical
        self.fd=fd;self.errors=errors;self.bus_off=bus_off
        if not bitrate or valid_frames<3 or not classical:self.disarm()

    def reset_fault_fixture(self):
        if self.ask or self.fd or self.bus_off or self.errors:raise PermissionError('Healthy bus and physical request OFF required')
        self.fault=False;self.disarm()

    def _ready(self,now):
        return (self.link and self.ask and not self.fault and not self.fd and not self.bus_off
                and self.bitrate in (250000,500000) and self.frames_seen>=3 and self.classical
                and self.nonce is not None and self.deadline is not None and now<self.deadline)

    def status(self):
        self.now()
        return dict(tier=self.tier,simulated=True,physical_qualified=False,epoch=self.epoch,
            bitrate=self.bitrate,frames_seen=self.frames_seen,errors=self.errors,bus_off=self.bus_off,
            fault_latched=self.fault,tx_requests=self.tx_requests,tx_flow_controls=self.tx_flow_controls,rx_frames=self.rx_frames,
            capture=self.capture,vehicle_connection_authorized=False)

    def handle(self,raw):
        with self.lock:
            try:return self._handle(raw)
            except (ValueError,PermissionError,TransportFault) as exc:
                self.event_seq+=1;self.events.append(dict(seq=self.event_seq,status='REFUSED',reason=type(exc).__name__,t_monotonic_s=self.last_time))
                raise

    def _handle(self,raw):
        msg=parse_json(raw)
        if set(msg)!= {'epoch','seq','command','args'}:raise ValueError('Unexpected envelope fields')
        if not self.link or msg['epoch']!=self.epoch:raise PermissionError('Disconnected/stale connection epoch')
        seq=msg['seq'];command=msg['command'];args=msg['args']
        if type(seq) is not int or not self.last_rpc<seq<=2**53 or type(command) is not str or type(args) is not dict:
            raise ValueError('Replayed/invalid request envelope')
        self.last_rpc=seq;now=self.now()
        allowed={'STAT':set(),'LEASE':set(),'HEARTBEAT':{'nonce','sequence'},'TIER':{'tier'},
                 'LIST':{'enabled'},'OBD':{'service','pid','freeze_frame'},'VBAT':set()}
        if command not in allowed or set(args)!=allowed[command]:raise PermissionError('Unknown command or arguments')
        if command=='STAT':result=self.status()
        elif command=='LEASE':
            self.disarm();self.nonce=uuid.uuid4().hex;self.deadline=now+self.LEASE_SECONDS;self.last_heart=0
            result={'nonce':self.nonce,'lease_s':self.LEASE_SECONDS}
        elif command=='HEARTBEAT':
            n=args['sequence']
            if self.nonce is None or args['nonce']!=self.nonce or type(n) is not int or not self.last_heart<n<=2**53:
                raise PermissionError('Expired/replayed heartbeat')
            self.last_heart=n;self.deadline=now+self.LEASE_SECONDS;result={'renewed':True}
        elif command=='TIER':
            tier=args['tier']
            if type(tier) is not int or tier not in (0,1):raise PermissionError('Write tier does not exist')
            if tier==0:self.disarm()
            elif not self._ready(now):raise PermissionError('Read-tier conditions not established')
            else:self.tier=1;self.capture=False
            result=self.status()
        elif command=='LIST':
            if type(args['enabled']) is not bool:raise ValueError('Capture state must be boolean')
            if self.tier!=0:raise PermissionError('Passive capture requires tier 0')
            self.capture=args['enabled'];result=self.status()
        elif command=='VBAT':result={'value':12.4,'unit':'V','source':'SIMULATED_PLUG_ADC','physical_qualified':False}
        else:result=self._obd(now,**args)
        return json.dumps({'epoch':self.epoch,'seq':seq,'result':result},allow_nan=False).encode()

    def _obd(self,now,service,pid,freeze_frame):
        payload=request_payload(service,pid,freeze_frame)
        if self.tier!=1 or not self._ready(now):self.disarm();raise PermissionError('Read tier is not admitted')
        if self.busy:raise PermissionError('Only one outstanding request is permitted')
        if self.last_request is not None and now-self.last_request<self.MIN_REQUEST_INTERVAL:raise PermissionError('Offline request rate exceeded')
        self.busy=True;self.last_request=now;self.tx_requests+=1;responses=[];final=set();waiting={}
        self.event_seq+=1;self.events.append(dict(seq=self.event_seq,status='SIMULATED_REQUEST_SENT',
            service=service,pid=pid,tx_seq=self.tx_requests,t_monotonic_s=now))
        try:
            for source,ecu in self.ecus.items():
                for frame in ecu.reply(payload):
                    current=self.now()
                    if self.tier!=1 or not self._ready(current):raise PermissionError('Admission expired during response')
                    self.rx_frames+=1
                    self.event_seq+=1;self.events.append(dict(seq=self.event_seq,status='SIMULATED_FRAME_RECEIVED',
                        source=source,rx_seq=self.rx_frames,t_monotonic_s=current,frame_bytes=len(frame)))
                    complete=self.assembler.feed(source,frame,current)
                    if complete is None and frame[0]>>4==1:
                        # A responder holds the rest of a long reply until it receives one
                        # flow control. It is the only extra frame this model admits: one per
                        # accepted first frame, to that responder, inside an admitted read.
                        # Fail this transaction immediately: an assembler timeout while
                        # reading another ECU must not erase this incomplete responder.
                        if not self.flow_control:raise TransportFault('Long reply requires modelled flow control')
                        self.tx_flow_controls+=1;self.event_seq+=1
                        self.events.append(dict(seq=self.event_seq,status='SIMULATED_FLOW_CONTROL_SENT',
                            source=source,fc_seq=self.tx_flow_controls,t_monotonic_s=current))
                    if complete is not None:
                        if source in final:raise TransportFault('Reply after a final fake ECU answer')
                        # A refusal is exactly 7F, the echoed request service and one reason byte.
                        negative=len(complete)==3 and complete[0]==NEGATIVE_RESPONSE and complete[1]==service
                        if negative and complete[2]==RESPONSE_PENDING:
                            waiting[source]=waiting.get(source,0)+1
                            if waiting[source]>MAX_RESPONSE_PENDING:raise TransportFault('Response-pending bound exceeded')
                            self.event_seq+=1;self.events.append(dict(seq=self.event_seq,status='SIMULATED_RESPONSE_PENDING',
                                source=source,rx_seq=self.rx_frames,t_monotonic_s=current))
                            continue
                        if not negative and (complete[0]!=service+0x40
                                or (service in PID_SERVICES and (len(complete)<2 or complete[1]!=pid))
                                or (service==2 and (len(complete)<3 or complete[2]!=freeze_frame))):
                            raise TransportFault('Uncorrelated fake ECU response')
                        final.add(source)
                        if negative:
                            self.event_seq+=1;self.events.append(dict(seq=self.event_seq,status='SIMULATED_NEGATIVE_REPLY',
                                source=source,nrc=complete[2],rx_seq=self.rx_frames,t_monotonic_s=current))
                        responses.append({'source':source,'raw_hex':complete.hex(),'rx_seq':self.rx_frames,
                                          't_monotonic_s':current,'simulated':True,'negative':negative,
                                          'response_pending_seen':waiting.pop(source,0)})
            # A responder left at response-pending never answered: incomplete, like no reply.
            if not responses or self.assembler.pending or waiting:raise TransportFault('Incomplete/no fake ECU response')
            return {'responses':responses,'request_service':service,'request_pid':pid,'tx_seq':self.tx_requests,
                    'request_t_monotonic_s':now,'rpc_seq':self.last_rpc,'simulated':True}
        except (ValueError,PermissionError,TransportFault):self.disarm();raise
        finally:self.busy=False


class CarOfflineTransport:
    """In-process fake endpoint only; cannot accept a serial/socket backend."""
    def __init__(self,module):
        if type(module) is not FakeCarModule:raise PermissionError('No commissioned car transport exists')
        self.module=module;self.epoch=module.connect();self.sequence=0;self.closed=False
    def call(self,command,**args):
        if self.closed:raise TransportFault('Offline link is closed')
        self.sequence+=1
        message=json.dumps(dict(epoch=self.epoch,seq=self.sequence,command=command,args=args),allow_nan=False).encode()
        raw=self.module.handle(message)
        try:response=parse_json(raw)
        except ValueError:self.close();raise TransportFault('Malformed offline response')
        if set(response)!= {'epoch','seq','result'} or response['epoch']!=self.epoch or type(response['seq']) is not int or response['seq']!=self.sequence or type(response['result']) is not dict:
            self.close();raise TransportFault('Response correlation failed')
        return response['result']
    def close(self):
        self.closed=True
        if self.module.epoch==self.epoch:self.module.disconnect()
