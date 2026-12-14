"""Synchronize reviewed passive values in the newly generated latch files."""
from pathlib import Path
import sys,re
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'stage-E'))
from hmi_schematic import balanced


def main():
    folder=ROOT/'electronics/fault_latch'
    values={'R3':('R0805','18k'),'R7':('R0805','2k2'),'R8':('R0805','10k'),'R12':('R0805','4k7'),'C1':('C0805','100n 25V')}
    for suffix in ('kicad_sch','kicad_pcb'):
        path=folder/('fault_latch.'+suffix);text=path.read_text()
        for ref,(package,value) in values.items():
            markers=([f'(symbol "GP:{ref}_{package}"',f'(symbol (lib_id "GP:{ref}_{package}")'] if suffix=='kicad_sch' else [f'(footprint "GP:{ref}_{package}"'])
            for marker in markers:
                start=text.index(marker);old=balanced(text,start)
                new,count=re.subn(r'\(property "Value" "[^"\n]*"',lambda _:'(property "Value" "'+value+'"',old,count=1)
                if count!=1:raise RuntimeError('Passive value property not found')
                text=text[:start]+new+text[start+len(old):]
        path.write_text(text)
    print('Latch passive values synchronized; refresh native libraries and checks.')


if __name__=='__main__':main()
