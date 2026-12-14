"""Preserve Stage C and create native-checkable Stage D working sources."""
from pathlib import Path
import shutil
ROOT=Path(__file__).resolve().parent

def main():
    source=ROOT.parent/'stage-C'
    for name in ('boards.py','design.json'):
        shutil.copy2(source/name,ROOT/name)
    text=(source/'kicad_generate.py').read_text()
    text=text.replace('x=-13.08 if isleft else 13.08','x=-12.7 if isleft else 12.7')
    text=text.replace('sx=','sx=')
    # Every component origin, wire length and pin endpoint is on the 1.27 mm grid.
    text=text.replace('sx=48+col*90; sy=45+row*43',
                      'sx=50.8+col*88.9; sy=50.8+row*43.18')
    text=text.replace('ex=x+(-4 if l else 4)','ex=x+(-5.08 if l else 5.08)')
    text=text.replace('electrical="passive"','electrical="passive"\n            if name=="meter_adc" and p.ref=="J2" and number in (1,2,3,5,6): electrical="power_out"')
    text=text.replace('electrical="passive"', 'electrical="passive"\n            if name=="isolation_signal":\n                if p.package=="SOIC16W":\n                    electrical="power_in" if number in (1,2,8,9,15,16) else "output" if number in (6,12,13,14) else "input"\n                elif p.ref in ("J1","J2") and number in (1,2): electrical="power_out"')
    text=text.replace('f\'(property "Value" {q(p.value)} (at 0 {height+1.5} 0) (effects (font (size 1 1))))\',',
      'f\'(property "Value" {q(p.value)} (at 0 {height+1.5} 0) (effects (font (size 1 1))))\',\n          f\'(property "Footprint" {q("GP:"+p.ref+"_"+p.package)} (at 0 0 0) (effects (font (size 1 1)) hide))\',')
    text=text.replace('q("GP:"+p.package)','q("GP:"+p.ref+"_"+p.package)')
    text=text.replace('C-dev','D-dev')
    (ROOT/'kicad_generate.py').write_text(text)

if __name__=='__main__':main()
