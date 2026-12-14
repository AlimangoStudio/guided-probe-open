"""Hardware-independent discovery and bounded services, no output enable method.

Limits do not replace independent hardware. Generator specifications remain OPEN.
"""
from dataclasses import dataclass
import math
from transports import ReadOnlyScpiMonitor,TransportFault

@dataclass(frozen=True)
class DeviceProfile:
    usb_serial:str
    vid:int
    pid:int
    expected_identity:str
    isolation_commissioned:bool=False

def serial_inventory():
    try:from serial.tools import list_ports
    except ImportError:return []
    return [{'port':p.device,'vid':p.vid,'pid':p.pid,'serial':p.serial_number} for p in list_ports.comports()]

class AutomaticMonitor:
    """Opens only exact, previously commissioned devices; never probes unknown ports."""
    def __init__(self,profiles,open_transport):
        self.profiles=profiles;self.open_transport=open_transport;self.active={};self.quarantined=[]
    def reconcile(self,inventory):
        self.quarantined=[]
        present={r['port'] for r in inventory}
        for port in list(self.active):
            if port not in present:self.active.pop(port).transport.close()
        for row in inventory:
            if row['port'] in self.active:continue
            matches=[p for p in self.profiles if p.usb_serial and (p.usb_serial,p.vid,p.pid)==(row['serial'],row['vid'],row['pid'])]
            if len(matches)!=1 or not matches[0].isolation_commissioned:
                self.quarantined.append({'port':row['port'],'reason':'Unknown, ambiguous or uncommissioned device'});continue
            p=matches[0]
            try:self.active[row['port']]=ReadOnlyScpiMonitor(self.open_transport(row['port']),p.expected_identity)
            except Exception as exc:self.quarantined.append({'port':row['port'],'reason':str(exc)})
        return {'connected':list(self.active),'quarantined':list(self.quarantined)}
    def measure(self,port,quantity):
        try:return self.active[port].measure(quantity)
        except Exception:
            if port in self.active:self.active.pop(port).transport.close()
            raise

def source_setpoints(voltage,current):
    if any(isinstance(v,bool) or not math.isfinite(v) for v in (voltage,current)):
        raise ValueError('Finite source settings required')
    if not 0<=voltage<=30 or not 0<=current<=5 or voltage*current>150:
        raise ValueError('Source setting exceeds operating limits')
    # Returned strings are not sent here. A qualified model adapter owns output admission.
    return (f'VOLT {voltage:.6g}',f'CURR {current:.6g}')

def load_setpoint(current,measured_voltage,*,current_capacity_A=None):
    if current_capacity_A is None:raise PermissionError('Load current envelope must be established for the selected hardware')
    if isinstance(current_capacity_A,bool) or not math.isfinite(current_capacity_A) or current_capacity_A<=0:
        raise ValueError('Invalid load current capacity')
    if any(isinstance(v,bool) or not math.isfinite(v) for v in (current,measured_voltage)):
        raise ValueError('Finite load settings required')
    if not 0<=current<=current_capacity_A or not 0<=measured_voltage<=30 or current*measured_voltage>100:
        raise ValueError('Load setting exceeds selected current capacity / 30V / 100W policy')
    return f'CURR {current:.6g}'

def generator_setpoints(*args,**kwargs):
    raise PermissionError('Generator amplitude, frequency, offset and load envelope are not established; output commands withheld')

def decode_affine_waveform(data,*,sample_interval,x_origin,y_increment,y_offset_codes,y_origin,signed=False):
    """Explicit affine 8-bit format. Vendor adapter must establish these meanings.

    Not a claim that every SCPI preamble uses the same offset convention.
    """
    values=(sample_interval,x_origin,y_increment,y_offset_codes,y_origin)
    if any(isinstance(v,bool) or not math.isfinite(v) for v in values) or sample_interval<=0 or y_increment<=0:
        raise ValueError('Invalid waveform scale')
    if not data or len(data)>16*1024*1024:raise ValueError('Empty or oversized waveform')
    codes=(v-256 if signed and v>=128 else v for v in data)
    return {'time_s':[x_origin+i*sample_interval for i in range(len(data))],
            'voltage_V':[(v-y_offset_codes)*y_increment+y_origin for v in codes],
            'physical_bandwidth_qualified':False}
