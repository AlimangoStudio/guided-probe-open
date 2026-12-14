"""Control-side encoder/display interface; NOT an electrical safety module."""
from pathlib import Path
import sys,json,csv,re
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'stage-D'))
from boards import Part
import kicad_generate as gen

def balanced(text,start):
    depth=0;quoted=False;escape=False
    for i in range(start,len(text)):
        c=text[i]
        if escape:escape=False;continue
        if quoted and c=='\\':escape=True;continue
        if c=='"':quoted=not quoted
        if not quoted:
            if c=='(':depth+=1
            elif c==')':
                depth-=1
                if depth==0:return text[start:i+1]
    raise ValueError('Unbalanced')

def parts():
    pins={i:'NC_GPB'+str(i-1) for i in range(1,9)}
    pins.update({9:'CTRL_3V3',10:'CTRL_0',11:'NC_11',12:'HMI_SCL',13:'HMI_SDA',14:'NC_14',15:'CTRL_0',16:'CTRL_0',17:'CTRL_0',18:'HMI_RESET',19:'NC_INTB',20:'NC_INTA',
                 21:'ENC1_A',22:'ENC1_B',23:'ENC1_SW',24:'ENC2_A',25:'ENC2_B',26:'ENC2_SW',27:'NC_GPA6',28:'NC_GPA7'})
    p=[Part('U1','MCP23017-E/SP','DIP28',pins,35,33,'MCP23017-E/SP; socketed narrow 300mil SPDIP-28'),
       Part('J1','HOST_CTRL_SIDE_3V3_ONLY','HDR4',{1:'CTRL_3V3',2:'CTRL_0',3:'HMI_SDA',4:'HMI_SCL'},8,12),
       Part('J2','OLED_LABELLED_HARNESS','HDR4',{1:'CTRL_0',2:'CTRL_3V3',3:'HMI_SCL',4:'HMI_SDA'},65,12,'SSD1306 128x64 3.3V I2C module; physical pin order must be verified'),
       Part('J3','ENCODER_1_A_COM_B_SW_COM','HDR5',{1:'ENC1_A',2:'CTRL_0',3:'ENC1_B',4:'ENC1_SW',5:'CTRL_0'},10,41),
       Part('J4','ENCODER_2_A_COM_B_SW_COM','HDR5',{1:'ENC2_A',2:'CTRL_0',3:'ENC2_B',4:'ENC2_SW',5:'CTRL_0'},65,41),
       Part('R1','2k2 SDA pullup REVIEW_PARALLEL','R0805',{1:'HMI_SDA',2:'CTRL_3V3'},24,8),
       Part('R2','2k2 SCL pullup REVIEW_PARALLEL','R0805',{1:'HMI_SCL',2:'CTRL_3V3'},24,14),
       Part('R3','10k reset','R0805',{1:'HMI_RESET',2:'CTRL_3V3'},45,8),
       Part('C1','100n reset','C0805',{1:'HMI_RESET',2:'CTRL_0'},55,8),
       Part('C2','100n supply','C0805',{1:'CTRL_3V3',2:'CTRL_0'},45,23),
       Part('C3','4u7 10V supply','C0805',{1:'CTRL_3V3',2:'CTRL_0'},45,29)]
    for i,(signal,x,y) in enumerate((('ENC1_A',18,30),('ENC1_B',18,36),('ENC1_SW',18,42),('ENC2_A',54,30),('ENC2_B',54,36),('ENC2_SW',54,42)),4):
        p.append(Part('R'+str(i),'10k input pullup','R0805',{1:signal,2:'CTRL_3V3'},x,y))
        p.append(Part('C'+str(i),'10n input filter','C0805',{1:signal,2:'CTRL_0'},x+5,y))
    return p

def main():
    original=gen.pads
    def pads(p):
        if p.package=='DIP28':
            return [(i,-3.81,-16.51+(i-1)*2.54,1.6,1.6,True) for i in range(1,15)]+[(i,3.81,16.51-(i-15)*2.54,1.6,1.6,True) for i in range(15,29)]
        return original(p)
    gen.pads=pads;p=parts();out=ROOT/'electronics/hmi_interface';out.mkdir(parents=True,exist_ok=True)
    schroot=gen.schematic('hmi_interface',p,out);path=out/'hmi_interface.kicad_sch';text=path.read_text()
    for ref,package in (('U1','DIP28'),('J1','HDR4')):
        start=text.index(f'(symbol "GP:{ref}_{package}"');old=balanced(text,start);lines=old.splitlines()
        for i,line in enumerate(lines):
            if '(pin passive line' not in line:continue
            number=int(re.search(r'\(number "(\d+)"',line)[1]);kind='passive'
            if ref=='J1' and number in (1,2):kind='power_out'
            if ref=='U1':
                if number in (9,10):kind='power_in'
                elif number==13:kind='bidirectional'
                elif number in (12,15,16,17,18,21,22,23,24,25,26):kind='input'
                elif number in (19,20,27,28):kind='output'
                else:kind='bidirectional' if number<=8 else 'passive'
            lines[i]=line.replace('(pin passive line',f'(pin {kind} line')
        text=text[:start]+'\n'.join(lines)+text[start+len(old):]
    path.write_text(text)
    report=gen.layout('hmi_interface',p,{'width':80,'depth':70},out,schroot)
    pcb=out/'hmi_interface.kicad_pcb';board_text=pcb.read_text()
    start=board_text.index('(footprint "GP:U1_DIP28"');old=balanced(board_text,start)
    board_text=board_text[:start]+old.replace('(attr smd)','(attr through_hole)')+board_text[start+len(old):]
    pcb.write_text(board_text)
    report['purpose']='CONTROL_SIDE_HMI_ONLY_NO_DUT_OR_SAFETY_SIGNAL';report['fabrication_released']=False
    (out/'layout-attempt.json').write_text(json.dumps(report,indent=2))
    (out/'connectivity.json').write_text(json.dumps([{'ref':x.ref,'value':x.value,'pins':x.pins} for x in p],indent=2))
    print('Generated',len(p),'component HMI schematic and partial 80x70mm layout; no STOP or energy nets.')

if __name__=='__main__':main()
