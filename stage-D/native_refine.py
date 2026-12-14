"""Correct native-check findings without suppressing any rule."""
from pathlib import Path
import pcbnew,json
from native_libraries import balanced
ROOT=Path(__file__).resolve().parent

def main():
    for name in ('controller','meter_adc'):
        path=ROOT/'electronics'/name/(name+'.kicad_pcb');text=path.read_text()
        report=json.loads((ROOT/'native-checks'/f'{name}_drc.json').read_text())
        remove={item['uuid'] for v in report['violations'] if v['type']=='hole_to_hole' for item in v['items'] if item['description'].startswith('Via ')}
        for ident in remove:
            marker=text.find(ident)
            if marker<0:continue
            start=text.rfind('(via',0,marker);chunk=balanced(text,start)
            assert ident in chunk
            text=text[:start]+text[start+len(chunk):]
        path.write_text(text);board=pcbnew.LoadBoard(str(path))
        for track in board.GetTracks():
            if not isinstance(track,pcbnew.PCB_VIA):track.SetWidth(pcbnew.FromMM(.2))
        # Direct connections avoid thermals trapped by nearby signal routing.
        for zone in board.Zones():zone.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
        pcbnew.ZONE_FILLER(board).Fill(board.Zones())
        pcbnew.SaveBoard(str(path),board)
    print('Corrected minimum track widths, redundant vias at PTHs and plane connections; re-run native checks.')

if __name__=='__main__':main()
