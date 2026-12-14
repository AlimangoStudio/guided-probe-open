"""Power-domain hardware fault latch; development circuit, not safety qualified.

CD4093BE NAND pinout: TI SCHS115D page 1. Input/reset timing, brownout,
fault response and component polarity require bench qualification.
"""
from pathlib import Path
import sys,json,re,shutil
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'stage-D'))
from boards import Part,load
import kicad_generate as gen
sys.path.insert(0,str(ROOT.parent/'stage-E'))
from hmi_schematic import balanced


def parts():
    p=[Part('U1','CD4093BE','DIP14',{1:'SET_N',2:'FAULT_Q_N',3:'FAULT_Q',4:'FAULT_Q_N',
        5:'FAULT_Q',6:'RESET_N',7:'POWER_0',8:'RESET_EDGE',9:'ALLOW_OFF',10:'RESET_ARM_N',
        11:'RESET_ARM',12:'RESET_ARM_N',13:'RESET_ARM_N',14:'POWER_P12'},35,32,'CD4093BE'),
       Part('U2','CD4093BE','DIP14',{1:'RESET_ARM',2:'SET_N',3:'RESET_N',4:'BOOT_FAULT',
        5:'BOOT_RC',6:'BOOT_RC',7:'POWER_0',8:'BOOT_FAULT',9:'BOOT_FAULT',10:'BOOT_OK_N',
        11:'NC_UNUSED_GATE',12:'POWER_0',13:'POWER_0',14:'POWER_P12'},65,32,'CD4093BE'),
       Part('J1','POWER_DOMAIN_LOAD_HARNESS','HDR5',{1:'POWER_P12',2:'POWER_0',3:'OC_FAULT_N',4:'LOAD_ALLOW',5:'CLAMP_RELEASE'},8,12),
       Part('J2','INDEPENDENT_NC_SAFETY_LOOP','HDR2',{1:'LOOP_FEED',2:'LOOP_OK'},8,35),
       Part('J3','PHYSICAL_MOMENTARY_RESET','HDR2',{1:'POWER_P12',2:'RESET_RAW'},8,50),
       Part('Q1','2N7002 fault clamp','SOT23',{1:'FAULT_GATE',2:'POWER_0',3:'CLAMP_RELEASE'},85,30,'2N7002 candidate'),
       Part('Q2','MMBT3904 allow sense','SOT23',{1:'ALLOW_BASE',2:'POWER_0',3:'ALLOW_OFF'},85,48,'MMBT3904LT1G candidate')]
    resistors=[('R1','1k','FAULT_Q','FAULT_GATE',80,23),('R2','100k','FAULT_GATE','POWER_0',90,24),
       ('R3','18k','LOAD_ALLOW','ALLOW_BASE',80,42),('R4','100k','ALLOW_BASE','POWER_0',90,43),
       ('R5','10k','POWER_P12','ALLOW_OFF',84,56),('R6','10k','RESET_RAW','POWER_0',18,66),
       ('R7','2k2','RESET_DRIVE','RESET_EDGE',36,66),('R8','10k','RESET_EDGE','POWER_0',46,66),
       ('R9','100k','POWER_P12','BOOT_RC',30,12),('R10','47k','POWER_P12','SET_N',36,54),
       ('R11','10k','POWER_P12','OC_FAULT_N',18,24),('R12','4k7','LOOP_OK','POWER_0',18,50),
       ('R13','1k','POWER_P12','LOOP_FEED',18,44)]
    p.extend(Part(r,v,'R0805',{1:a,2:b},x,y) for r,v,a,b,x,y in resistors)
    capacitors=[('C1','100n 25V','RESET_RAW','RESET_DRIVE',26,66),
                ('C2','100n 25V','BOOT_RC','POWER_0',40,12),
                ('C3','100n 25V','POWER_P12','POWER_0',30,44),
                ('C4','100n 25V','POWER_P12','POWER_0',60,44),
                ('C5','10u 25V','POWER_P12','POWER_0',18,12)]
    p.extend(Part(r,v,'C0805',{1:a,2:b},x,y) for r,v,a,b,x,y in capacitors)
    # Our diode footprint convention is pin 1=cathode, 2=anode.
    diodes=[('D1','RESET_EDGE','POWER_0',56,66),('D2','POWER_P12','RESET_EDGE',66,66),
            ('D3','POWER_P12','BOOT_RC',50,12),('D4','OC_FAULT_N','SET_N',46,54),
            ('D5','LOOP_OK','SET_N',56,54),('D6','BOOT_OK_N','SET_N',66,54)]
    p.extend(Part(r,'BAT54WS','SOD323',{1:k,2:a},x,y,'BAT54WS-E3-08 candidate; cathode marking must be verified') for r,k,a,x,y in diodes)
    return p


def load_revision():
    p=load()
    # Guard band the branch comparators below the 5 A ceiling, including the
    # currently documented illustrative tolerance/offset budget. This is not
    # a substitute for an independent total-current or power monitor.
    next(x for x in p if x.ref=='R6').value='95k3 0.1%'
    terminal=next(x for x in p if x.ref=='J1')
    terminal.value='691137710002 guarded load input';terminal.mpn='Wurth 691137710002; 5.00 mm pitch; 1.30 mm finished holes'
    for tag,ref,feedback in (('A','R11','R41'),('B','R12','R42')):
        shunt=next(x for x in p if x.ref==ref)
        shunt.value='13FPR100E 0R1 3W Kelvin';shunt.mpn='Ohmite 13FPR100E; custom lead-form fit unqualified'
        shunt.pins[3]='SENSE_'+tag+'_P';shunt.pins[4]='SENSE_'+tag+'_N'
        next(x for x in p if x.ref==feedback).pins[1]='SENSE_'+tag+'_P'
    for ref,x in (('Q5',44),('Q6',79)):
        clamp=next(xp for xp in p if xp.ref==ref);clamp.x=x;clamp.y=20
    comparator=next(x for x in p if x.ref=='U3')
    comparator.pins[2]='SENSE_A_P';comparator.pins[6]='SENSE_B_P'
    comparator.pins[1]='OC_FAULT_N';comparator.pins[7]='OC_FAULT_N'
    p.append(Part('J3','HARDWARE_LATCH_REQUIRED','HDR5',
        {1:'POWER_P12',2:'POWER_0',3:'OC_FAULT_N',4:'LOAD_ALLOW',5:'RELEASE_BASE'},125,68))
    p.append(Part('J4','INDEPENDENT_MONITOR_KELVIN_HARNESS','HDR6',
        {1:'SENSE_A_P',2:'SENSE_A_N',3:'SENSE_B_P',4:'SENSE_B_N',5:'LOAD_DRAIN',6:'POWER_0'},120,12))
    return p


def generate(name,p,width,height):
    folder=ROOT/'electronics'/name
    if folder.exists():raise RuntimeError('Inspect existing '+name+' sources before regenerating')
    folder.mkdir()
    original=gen.pads
    def pads(part):
        if part.package=='DIP14':
            return [(i,-3.81,-7.62+(i-1)*2.54,1.6,1.6,True) for i in range(1,8)]+[(i,3.81,7.62-(i-8)*2.54,1.6,1.6,True) for i in range(8,15)]
        return original(part)
    gen.pads=pads
    schroot=gen.schematic(name,p,folder)
    source=folder/(name+'.kicad_sch');text=source.read_text()
    for part in p:
        if part.package!='DIP14':continue
        start=text.index(f'(symbol "GP:{part.ref}_DIP14"');old=balanced(text,start);lines=old.splitlines()
        for i,line in enumerate(lines):
            if '(pin passive line' not in line:continue
            number=int(re.search(r'\(number "(\d+)"',line)[1])
            kind='power_in' if number in (7,14) else ('output' if number in (3,4,10,11) else 'input')
            lines[i]=line.replace('(pin passive line',f'(pin {kind} line')
        text=text[:start]+'\n'.join(lines)+text[start+len(old):]
    if name=='fault_latch':
        start=text.index('(symbol "GP:J1_HDR5"');old=balanced(text,start)
        lines=old.splitlines()
        for i,line in enumerate(lines):
            if '(pin passive line' in line and any(f'(number "{n}"' in line for n in (1,2)):
                lines[i]=line.replace('(pin passive line','(pin power_out line')
        text=text[:start]+'\n'.join(lines)+text[start+len(old):]
    source.write_text(text);gen.layout(name,p,dict(width=width,depth=height),folder,schroot)
    pcb=folder/(name+'.kicad_pcb');text=pcb.read_text()
    for part in p:
        if part.package!='DIP14':continue
        start=text.index(f'(footprint "GP:{part.ref}_DIP14"');old=balanced(text,start)
        text=text[:start]+old.replace('(attr smd)','(attr through_hole)')+text[start+len(old):]
    pcb.write_text(text)
    shutil.copy2(ROOT.parent/'stage-E/electronics/hmi_interface/hmi_interface.kicad_pro',folder/(name+'.kicad_pro'))
    (folder/'connectivity.json').write_text(json.dumps([dict(ref=x.ref,value=x.value,pins=x.pins) for x in p],indent=2))
    gen.pads=original


def main():
    generate('fault_latch',parts(),100,80)
    generate('load_cc',load_revision(),140,90)
    print('Created hardware-latch circuit and load harness revision; not qualified or released.')


if __name__=='__main__':main()
