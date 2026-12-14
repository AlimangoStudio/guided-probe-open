"""Isolated ADC digital interface; no isolated power or system safety approval.

Pin reference: TI ISO774x SLLSEP4K Fig4-2/Table4-1. Non-F variant defaults high.
Controller and meter supplies must be independently supplied by qualified barriers.
"""
from pathlib import Path
import json
from boards import Part
import kicad_generate as gen
ROOT=Path(__file__).resolve().parent

def parts():
    p=[]
    for idx,y in ((1,22),(2,58)):
        forward=('SPI_SCLK','SPI_MOSI','ADC_CS') if idx==1 else ('ADC_RESET','ADC_START','UNUSED_LOW')
        reverse='SPI_MISO' if idx==1 else 'ADC_DRDY'
        pins={1:'CTRL_3V3',2:'CTRL_0',3:forward[0]+'_C',4:forward[1]+'_C',5:forward[2]+'_C',6:reverse+'_C',7:'CTRL_3V3',8:'CTRL_0',
              9:'METER_0',10:'METER_3V3',11:reverse+'_M',12:forward[2]+'_M',13:forward[1]+'_M',14:forward[0]+'_M',15:'METER_0',16:'METER_3V3'}
        if idx==2:pins[5]='CTRL_0';pins[12]='NC_UNUSED_OUT'
        p.append(Part(f'U{idx}','ISO7741DWR non-F','SOIC16W',pins,54,y,'ISO7741DWR; DW wide-body, NOT basic-insulation B suffix'))
        for side,x,rail,ground in (('C',42,'CTRL_3V3','CTRL_0'),('M',66,'METER_3V3','METER_0')):
            p.append(Part(f'C{idx}{side}1','100n 16V','C0805',{1:rail,2:ground},x,y-7))
            p.append(Part(f'C{idx}{side}2','1u 16V','C0805',{1:rail,2:ground},x,y+8))
    control=['CTRL_3V3','CTRL_0','SPI_SCLK_C','SPI_MOSI_C','SPI_MISO_C','ADC_CS_C','ADC_DRDY_C','ADC_RESET_C','ADC_START_C']
    meter=['METER_3V3','METER_0','SPI_SCLK_M','SPI_MOSI_M','SPI_MISO_M','ADC_CS_M','ADC_DRDY_M','ADC_RESET_M','ADC_START_M']
    p += [Part('J1','CONTROL_SIDE_ONLY','HDR9',dict(enumerate(control,1)),15,25),
          Part('J2','METER_SIDE_ONLY','HDR9',dict(enumerate(meter,1)),95,25)]
    return p

def main():
    original=gen.pads
    def pads(part):
        if part.package=='SOIC16W':
            return [(i,-4.65,-4.445+(i-1)*1.27,1.5,.6,False) for i in range(1,9)]+[(i,4.65,4.445-(i-9)*1.27,1.5,.6,False) for i in range(9,17)]
        return original(part)
    gen.pads=pads
    p=parts();out=ROOT/'electronics/isolation_signal';out.mkdir(exist_ok=True)
    schroot=gen.schematic('isolation_signal',p,out)
    report=gen.layout('isolation_signal',p,{'width':110,'depth':90},out,schroot)
    report['status']='UNQUALIFIED_SIGNAL_BARRIER_ONLY_NO_ISOLATED_POWER'
    report['system_working_voltage_rating']='BLOCKED_PENDING_BARRIER_AND_POWER_REVIEW'
    report['adapter_harness_required']=True
    # Interface prefixes distinguish the otherwise same-name nets across the barrier.
    (out/'implementation.json').write_text(json.dumps(report,indent=2))
    (out/'connectivity.json').write_text(json.dumps([{'ref':x.ref,'value':x.value,'pins':x.pins,'mpn':x.mpn} for x in p],indent=2))
    print('Generated isolated signal interface development schematic and partial layout; NOT a complete isolation module.')

if __name__=='__main__':main()
