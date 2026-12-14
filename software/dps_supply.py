"""Original DPS5005 protocol implementation. No output-ON capability released.

Register facts: vendor CNC protocol V1.2. Current readback decimal table conflicts
with its worked example; raw counts are retained until a model is calibrated.
"""
from decimal import Decimal,InvalidOperation
from transports import crc16_modbus,read_holding_request,parse_holding_response,TransportFault

def single_write(address,register,value):
    if type(address) is not int or not 1<=address<=247 or type(register) is not int or type(value) is not int or not 0<=value<=65535:raise ValueError('Invalid Modbus write')
    if register not in (0,1,9) or register==9 and value!=0:raise PermissionError('Only bounded setpoints and output OFF are implemented')
    if register==0 and value>3000 or register==1 and value>5000:raise ValueError('Workstation source hard ceiling exceeded')
    frame=bytes((address,6))+register.to_bytes(2,'big')+value.to_bytes(2,'big')
    return frame+crc16_modbus(frame)

def encode_setpoints(voltage,current):
    if isinstance(voltage,bool) or isinstance(current,bool):raise ValueError('Boolean setpoint rejected')
    try:v=Decimal(str(voltage));i=Decimal(str(current))
    except InvalidOperation as exc:raise ValueError('Invalid numeric setpoint') from exc
    if not v.is_finite() or not i.is_finite() or not 0<=v<=30 or not 0<=i<=5 or v*i>150:raise ValueError('30V / 5A / 150W operating envelope exceeded')
    if v*100!=(v*100).to_integral_value() or i*1000!=(i*1000).to_integral_value():raise ValueError('Requested setting is below module command resolution')
    return int(v*100),int(i*1000)

class Dps5005:
    def __init__(self,bus,address=1,*,current_read_decimals=None,external_cutoff=None):
        self.bus=bus;self.address=address
        if current_read_decimals not in (None,2,3):raise ValueError('Current scale must be commissioned explicitly')
        self.current_read_decimals=current_read_decimals
        self.external_cutoff=external_cutoff
    def read_raw(self):
        response=self.bus.exchange(read_holding_request(self.address,0,13))
        values=parse_holding_response(response,self.address,13)
        return {'voltage_V':values[2]/100,'current_counts':values[3],
          'current_A':None if self.current_read_decimals is None else values[3]/10**self.current_read_decimals,
          'output_state':values[9],'model':values[11],'firmware':values[12],
          'independent_sensing':False,'qualified_for_workstation':False,'raw_registers':list(values)}
    def off(self):
        if self.read_raw()['model']!=5005:raise TransportFault('Uncommissioned module model; refusing register writes')
        request=single_write(self.address,9,0);reply=self.bus.exchange(request)
        if reply!=request:raise TransportFault('Output OFF acknowledgement mismatch')
        state=self.read_raw()
        if state['output_state']!=0:raise TransportFault('Module did not report output OFF')
        return state
    def set_while_off(self,voltage,current):
        v,i=encode_setpoints(voltage,current)
        if self.external_cutoff is None or self.external_cutoff.open_verified() is not True:
            raise PermissionError('Independent output disconnect must be verified open before module setpoint writes')
        self.off()
        for register,value in ((0,v),(1,i)):
            if self.external_cutoff.open_verified() is not True:raise PermissionError('Output disconnect proof lost')
            request=single_write(self.address,register,value)
            if self.bus.exchange(request)!=request:raise TransportFault('Setpoint write acknowledgement mismatch')
        state=self.read_raw()
        if state['output_state'] or tuple(state['raw_registers'][:2])!=(v,i):raise TransportFault('Setpoint/output readback mismatch')
        return state
    def enable(self):raise PermissionError('Independent cutoff, limits, sensing and fault qualification are incomplete; output ON withheld')
