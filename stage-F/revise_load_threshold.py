"""Apply the reviewed branch threshold to existing native files, preserving copper."""
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'stage-E'))
from hmi_schematic import balanced


def main():
    folder=ROOT/'electronics/load_cc'
    for suffix,markers in (
        ('kicad_sch',['(symbol "GP:R6_R0805"','(symbol (lib_id "GP:R6_R0805")']),
        ('kicad_pcb',['(footprint "GP:R6_R0805"'])):
        path=folder/('load_cc.'+suffix);text=path.read_text()
        for marker in markers:
            start=text.index(marker);old=balanced(text,start)
            if '"95k3 0.1%"' in old:continue
            if old.count('"84k5 0.1%"')!=1:raise ValueError('Unexpected R6 value')
            text=text[:start]+old.replace('"84k5 0.1%"','"95k3 0.1%"')+text[start+len(old):]
        path.write_text(text)
    print('R6 synchronized; refresh native libraries, netlist, ERC/DRC and audit.')


if __name__=='__main__':main()
