"""Remove unused stitch vias and isolated copper; mark unused module EN as NC."""
from pathlib import Path
import pcbnew,json,uuid
from native_libraries import balanced
ROOT=Path(__file__).resolve().parent

def main():
    for name in ('controller','meter_adc'):
        path=ROOT/'electronics'/name/(name+'.kicad_pcb');text=path.read_text()
        data=json.loads((ROOT/'native-checks'/f'{name}_drc.json').read_text())
        remove={item['uuid'] for v in data['violations']+data['unconnected_items'] for item in v['items'] if item['description'].startswith('Via [CTRL_0]')}
        for ident in remove:
            marker=text.find(ident)
            if marker<0:continue
            start=text.rfind('(via',0,marker);chunk=balanced(text,start)
            assert ident in chunk;text=text[:start]+text[start+len(chunk):]
        path.write_text(text);b=pcbnew.LoadBoard(str(path))
        for zone in b.Zones():zone.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        if name=='controller':
            for fp in b.GetFootprints():
                if fp.GetReference()=='J1':
                    for pad in fp.Pads():
                        if pad.GetNumber()=='2':pad.SetNetCode(0)
        pcbnew.ZONE_FILLER(b).Fill(b.Zones());pcbnew.SaveBoard(str(path),b)
    path=ROOT/'electronics/controller/controller.kicad_sch';text=path.read_text()
    if '(label "EN"' in text:
        start=text.index('(label "EN"');chunk=balanced(text,start);text=text[:start]+text[start+len(chunk):]
        # Generated EN stub originates at (38.1,41.91), on the documented pin grid.
        start=text.index('(wire (pts (xy 38.099999999999994 41.91)') if '(wire (pts (xy 38.099999999999994 41.91)' in text else text.index('(wire (pts (xy 38.1 41.91)')
        chunk=balanced(text,start);text=text[:start]+f'(no_connect (at 38.1 41.91) (uuid "{uuid.uuid4()}"))'+text[start+len(chunk):]
        path.write_text(text)
    print('Removed isolated return copper and unused stitch vias; controller EN intentionally unconnected.')

if __name__=='__main__':main()
