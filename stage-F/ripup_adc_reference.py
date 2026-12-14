"""Remove the routed reference branch that obstructs the remaining pin escapes.

Backs up copper first. Does not change the reference circuit or component nets.
"""
from pathlib import Path
from datetime import datetime,timezone
import shutil,sys,argparse
import pcbnew
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'stage-D'))
from native_libraries import balanced


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--net',action='append',choices=('/REF_2V5','/SPI_SCLK','/SPI_MOSI','/SPI_MISO','/ADC_DRDY'))
    nets=parser.parse_args().net or ['/REF_2V5']
    path=ROOT/'electronics/meter_adc_four_layer/meter_adc_four_layer.kicad_pcb'
    shutil.copy2(path,ROOT/'backups'/('adc-before-reference-ripup-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')+'.kicad_pcb'))
    board=pcbnew.LoadBoard(str(path));text=path.read_text();removed=0
    for item in board.GetTracks():
        if item.GetNetname() not in nets:continue
        ident=item.m_Uuid.AsString();marker=text.index(ident)
        start=text.rfind('(via' if isinstance(item,pcbnew.PCB_VIA) else '(segment',0,marker)
        chunk=balanced(text,start)
        if ident not in chunk:raise RuntimeError('Copper removal scope mismatch')
        text=text[:start]+text[start+len(chunk):];removed+=1
    path.write_text(text);print('Copper items removed with backup:',removed,'nets:',nets)


if __name__=='__main__':main()
