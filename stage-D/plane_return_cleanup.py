"""Replace redundant controller ground traces with the stitched return planes."""
from pathlib import Path
import re,pcbnew
from native_libraries import balanced
ROOT=Path(__file__).resolve().parent

def main():
    path=ROOT/'electronics/controller/controller.kicad_pcb'
    b=pcbnew.LoadBoard(str(path));code=b.FindNet('CTRL_0').GetNetCode();text=path.read_text();pos=0;removed=0
    while True:
        start=text.find('(segment',pos)
        if start<0:break
        chunk=balanced(text,start)
        if re.search(r'\(net\s+(?:'+str(code)+r'|"CTRL_0")\s*\)',chunk):
            text=text[:start]+text[start+len(chunk):];pos=start;removed+=1
        else:pos=start+len(chunk)
    path.write_text(text);b=pcbnew.LoadBoard(str(path));pcbnew.ZONE_FILLER(b).Fill(b.Zones());pcbnew.SaveBoard(str(path),b)
    print('Removed redundant controller return traces:',removed,'; native DRC required.')

if __name__=='__main__':main()
