"""Small original offline decoder; no manufacturer tables or diagnosis inference."""
import json
from pathlib import Path

TABLE=json.loads((Path(__file__).parent/'car_pid_reference.json').read_text())


def supported_pids(base,data):
    if type(base) is not int or base not in range(0,225,32) or len(data)!=4:
        raise ValueError('Four-byte supported-PID bitmap required')
    bits=int.from_bytes(data,'big')
    return [base+i for i in range(1,33) if bits & (1<<(32-i))]


def dtc_words(data):
    """Decode already-extracted two-byte DTC words, not an entire CAN reply."""
    if type(data) is not bytes or len(data)%2:raise ValueError('Complete DTC words required')
    codes=[]
    for a,b in zip(data[::2],data[1::2]):
        if not (a or b):continue
        codes.append(f'{"PCBU"[a>>6]}{(a>>4)&3}{a&15:X}{b:02X}')
    return codes


def negative_response(service,payload):
    """Row for an exact 7F/service/reason refusal, else None. The reason byte stays raw:
    no reason-name table is carried until one is checked against a citable source."""
    if type(service) is not int or type(payload) is not bytes or len(payload)!=3 or payload[0]!=0x7F or payload[1]!=service:
        return None
    return {'service':service,'pid':None,'raw_hex':payload.hex(),'kind':'NEGATIVE_RESPONSE','nrc':payload[2],
            'value':None,'unit':None,'diagnosis':None,'physical_qualified':False}


def decode_response(service,pid,payload):
    if type(payload) is not bytes or not payload or payload[0]!=service+0x40:
        raise ValueError('Wrong or negative response service')
    result={'service':service,'pid':pid,'raw_hex':payload.hex(),'kind':'RAW_UNDECODED',
            'value':None,'unit':None,'diagnosis':None,'physical_qualified':False}
    if service in (1,2,6,9):
        if len(payload)<2 or payload[1]!=pid:raise ValueError('Response PID does not match request')
        if service==2:
            # DRAFT layout: the freeze-frame number follows the PID in the reply.
            if len(payload)<3:raise ValueError('Freeze-frame reply without a frame number')
            result['freeze_frame']=payload[2];data=payload[3:]
        else:data=payload[2:]
        if pid in range(0,225,32):
            # DRAFT: services 02, 06 and 09 are assumed to share the four-byte support bitmap of service 01.
            result.update(kind='SUPPORTED_PIDS',value=supported_pids(pid,data));return result
    else:data=payload[1:]
    # Mode 03 wire framing/count conventions remain out of this subset.
    # The separate dtc_words API is exercised on explicit synthetic words.
    if service==1:
        row=TABLE['mode01'].get(f'{pid:02X}')
        if row:
            if len(data)!=row['bytes']:raise ValueError('PID data length mismatch')
            raw=int.from_bytes(data,'big')
            result.update(kind='NUMERIC_OBSERVATION',name=row['name'],
                          value=raw*row['scale']+row['offset'],unit=row['unit'])
    if service==9 and pid==2:
        # Only the explicit fixture layout is admitted here. Production
        # message-count variants and transport addressing remain unqualified.
        if len(data)!=18 or data[0]!=1:raise ValueError('Unsupported VIN response layout')
        vin=data[1:].decode('ascii')
        if any(c not in 'ABCDEFGHJKLMNPRSTUVWXYZ0123456789' for c in vin):raise ValueError('Invalid VIN characters')
        result.update(kind='VEHICLE_IDENTIFIER',value=vin)
    return result
