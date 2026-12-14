"""Independent analog load monitor prototype; not a qualified safety circuit.

AD633AR SOIC pinout differs from AD633AN PDIP. INA826 SOIC pinout is
also not a conventional op-amp pinout. Pin mappings follow manufacturer PDFs.
"""
from pathlib import Path
import sys,re,json,shutil
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'stage-D'))
from boards import Part
import kicad_generate as gen
sys.path.insert(0,str(ROOT.parent/'stage-E'))
from hmi_schematic import balanced


def parts():
    p=[Part('J1','QUALIFIED_KELVIN_INPUTS_ONLY','HDR6',
       {1:'SENSE_A_P',2:'SENSE_A_N',3:'SENSE_B_P',4:'SENSE_B_N',5:'LOAD_V_SENSE',6:'POWER_0'},8,16),
       Part('J2','MONITORED_ISOLATED_ANALOG_RAILS','HDR5',
       {1:'POWER_P15',2:'POWER_N15',3:'POWER_0',4:'POWER_REF2V5',5:'OC_FAULT_N'},90,16),
       Part('U3','OPA197IDBVR','SOT235',{1:'I_TOTAL',2:'POWER_N15',3:'I_AVG',4:'I_FB',5:'POWER_P15'},50,25),
       Part('U4','OPA197IDBVR','SOT235',{1:'V_QUARTER',2:'POWER_N15',3:'V_DIV',4:'V_QUARTER',5:'POWER_P15'},30,57),
       Part('U5','AD633ARZ','SOIC8',{1:'I_TOTAL',2:'POWER_0',3:'POWER_N15',4:'POWER_0',
            5:'POWER_PRODUCT',6:'POWER_P15',7:'V_QUARTER',8:'POWER_0'},55,50,'AD633ARZ SOIC; NOT AD633AN PDIP pinout'),
       Part('U6','OPA197IDBVR','SOT235',{1:'P_TRIP',2:'POWER_N15',3:'POWER_REF2V5',4:'P_FB',5:'POWER_P15'},78,48),
       Part('U7','TLV1702AIDGKR comparator','VSSOP8',{1:'OC_FAULT_N',2:'POWER_PRODUCT',3:'P_TRIP',
            4:'POWER_0',5:'POWER_REF2V5',6:'I_COMPARE',7:'OC_FAULT_N',8:'POWER_P15'},78,65)]
    for idx,tag,y in ((1,'A',18),(2,'B',37)):
        p.append(Part('U'+str(idx),'INA826AID','SOIC8',
          {1:f'SENSE_{tag}_N',2:f'RG_{tag}_1',3:f'RG_{tag}_2',4:f'SENSE_{tag}_P',
           5:'POWER_N15',6:'POWER_0',7:f'I_{tag}',8:'POWER_P15'},30,y,'INA826AID SOIC pinout'))
    rs=[('R1','2k94 0.1%','RG_A_1','RG_A_2',30,10),('R2','2k94 0.1%','RG_B_1','RG_B_2',30,45),
        ('R3','40k2 0.1%','I_A','I_AVG',42,18),('R4','40k2 0.1%','I_B','I_AVG',42,34),
        ('R5','10k 0.1%','I_TOTAL','I_FB',57,20),('R6','10k 0.1%','I_FB','POWER_0',57,30),
        ('R7','100k 0.1%','LOAD_V_SENSE','V_DROP1',12,49),
        ('R8','100k 0.1%','V_DROP1','V_DROP2',12,56),
        ('R9','100k 0.1%','V_DROP2','V_DIV',12,63),
        ('R10','100k 0.1%','V_DIV','POWER_0',23,64),
        ('R11','5k6 0.1%','P_TRIP','P_FB',72,40),('R12','10k 0.1%','P_FB','POWER_0',83,40),
        ('R13','22k 0.1%','I_TOTAL','I_COMPARE',60,65),('R14','10k 0.1%','I_COMPARE','POWER_0',60,72)]
    p.extend(Part(r,v,'R0805',{1:a,2:b},x,y) for r,v,a,b,x,y in rs)
    # Local rail bypasses; actual loop inductance/decoupling must be reviewed.
    for idx,(ref,x,y) in enumerate((('U1',30,18),('U2',30,37),('U3',50,25),('U4',30,57),('U5',55,50),('U6',78,48)),1):
        p.extend([Part('C'+str(2*idx-1),'100n 50V','C0805',{1:'POWER_P15',2:'POWER_0'},x-7,y-3),
                  Part('C'+str(2*idx),'100n 50V','C0805',{1:'POWER_0',2:'POWER_N15'},x+7,y+3)])
    p.append(Part('C13','100n 50V','C0805',{1:'POWER_P15',2:'POWER_0'},88,65))
    return p


def pin_type(part,pin):
    if part.ref=='J2':return 'power_out' if pin in (1,2,3,4) else 'passive'
    if part.ref in ('U1','U2'):return 'power_in' if pin in (5,8) else 'output' if pin==7 else 'input' if pin in (1,4,6) else 'passive'
    if part.ref=='U5':return 'power_in' if pin in (3,6) else 'output' if pin==5 else 'input'
    if part.ref=='U7':return 'power_in' if pin in (4,8) else 'open_collector' if pin in (1,7) else 'input'
    return None


def main():
    folder=ROOT/'electronics/load_monitor'
    if folder.exists():raise RuntimeError('Refuse to overwrite existing monitor')
    folder.mkdir();p=parts();root=gen.schematic('load_monitor',p,folder)
    path=folder/'load_monitor.kicad_sch';text=path.read_text()
    for part in p:
        if part.ref not in ('J2','U1','U2','U5','U7'):continue
        start=text.index(f'(symbol "GP:{part.ref}_{part.package}"');old=balanced(text,start);lines=old.splitlines()
        for i,line in enumerate(lines):
            if '(pin passive line' not in line:continue
            n=int(re.search(r'\(number "(\d+)"',line)[1]);kind=pin_type(part,n)
            lines[i]=line.replace('(pin passive line',f'(pin {kind} line')
        text=text[:start]+'\n'.join(lines)+text[start+len(old):]
    path.write_text(text);gen.layout('load_monitor',p,dict(width=100,depth=80),folder,root)
    shutil.copy2(ROOT/'electronics/fault_latch/fault_latch.kicad_pro',folder/'load_monitor.kicad_pro')
    (folder/'connectivity.json').write_text(json.dumps([dict(ref=x.ref,value=x.value,pins=x.pins) for x in p],indent=2))
    print('Generated monitor development sources; native checks required.')


if __name__=='__main__':main()
