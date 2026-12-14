"""Bounded receive-only Classical CAN ISO-TP subset for offline fixtures.

No flow-control frame is generated here, no CAN IDs are selected, and no interface
is opened. The fake module only counts a modelled flow control (GP-CAR-008). This cannot provide active multi-frame vehicle diagnostics.
"""
import math


class CaptureAssembler:
    def __init__(self,max_payload=512,max_sources=8,timeout_s=.1):
        if type(max_payload) is not int or not 8<=max_payload<=4095:raise ValueError('Invalid payload bound')
        if type(max_sources) is not int or not 1<=max_sources<=8:raise ValueError('Invalid source bound')
        if type(timeout_s) not in (int,float) or not math.isfinite(timeout_s) or not 0<timeout_s<=1:
            raise ValueError('Invalid offline timeout')
        self.max_payload=max_payload;self.max_sources=max_sources;self.timeout=timeout_s;self.pending={};self.last_time=None

    def clear(self):self.pending.clear()

    def feed(self,source,frame,now):
        if type(now) not in (int,float) or not math.isfinite(now) or now<0 or (self.last_time is not None and now<self.last_time):
            self.clear();raise ValueError('Invalid/backward capture clock')
        self.last_time=now
        stale=[s for s,p in self.pending.items() if now-p['time']>=self.timeout]
        for s in stale:del self.pending[s]
        if type(source) is not str or not 1<=len(source)<=64:raise ValueError('Bounded capture source required')
        try:
            if type(frame) is not bytes or not 2<=len(frame)<=8:raise ValueError('Classical data frame required')
            kind=frame[0]>>4
            if kind==0:
                n=frame[0]&15
                if source in self.pending or not 1<=n<=7 or n>len(frame)-1:raise ValueError('Invalid/interleaved single frame')
                return frame[1:1+n]
            if kind==1:
                n=((frame[0]&15)<<8)|frame[1]
                if source in self.pending or len(frame)!=8 or not 8<=n<=self.max_payload:raise ValueError('Invalid first frame')
                if len(self.pending)>=self.max_sources:raise ValueError('Too many incomplete responders')
                self.pending[source]={'size':n,'data':bytearray(frame[2:]),'next':1,'time':now};return None
            if kind==2:
                p=self.pending.get(source)
                if p is None or frame[0]&15!=p['next']:raise ValueError('Unsolicited/out-of-order continuation')
                remaining=p['size']-len(p['data'])
                if len(frame)-1<min(7,remaining):raise ValueError('Truncated continuation')
                p['data'].extend(frame[1:1+min(7,remaining)]);p['time']=now;p['next']=(p['next']+1)%16
                if len(p['data'])==p['size']:
                    del self.pending[source];return bytes(p['data'])
                return None
            raise ValueError('Flow control, extended lengths and CAN FD are not supported here')
        except ValueError:
            self.pending.pop(source,None);raise


def fixture_frames(payload):
    """Synthetic frames only; cannot address a CAN controller or vehicle."""
    if type(payload) is not bytes or not 1<=len(payload)<=512:raise ValueError('Bounded fake payload required')
    if len(payload)<=7:return [bytes([len(payload)])+payload+bytes(7-len(payload))]
    frames=[bytes([0x10|(len(payload)>>8),len(payload)&255])+payload[:6]];seq=1
    for start in range(6,len(payload),7):
        chunk=payload[start:start+7];frames.append(bytes([0x20|seq])+chunk+bytes(7-len(chunk)));seq=(seq+1)%16
    return frames
