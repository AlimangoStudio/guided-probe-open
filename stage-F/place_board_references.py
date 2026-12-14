"""Move reference labels clear of exposed pads/vias; never suppress DRC."""
from pathlib import Path
import pcbnew
import argparse
ROOT=Path(__file__).resolve().parent


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--board',choices=('meter_adc_four_layer','isolation_signal','fault_latch','load_monitor','load_cc'),default='meter_adc_four_layer');name=parser.parse_args().board
    path=ROOT/'electronics'/name/(name+'.kicad_pcb')
    maxx,maxy=(139,89) if name=='load_cc' else (109,89) if name=='isolation_signal' else (99,79)
    board=pcbnew.LoadBoard(str(path));footprints=list(board.GetFootprints())
    obstacles=[p.GetBoundingBox().GetInflated(pcbnew.FromMM(.25)) for f in footprints for p in f.Pads()]
    obstacles.extend(v.GetBoundingBox().GetInflated(pcbnew.FromMM(.25)) for v in board.GetTracks() if isinstance(v,pcbnew.PCB_VIA))
    texts={f.GetReference():f.Reference() for f in footprints}
    moved=[]
    for fp in footprints:
        ref=fp.Reference();old=ref.GetPosition();ref.SetTextAngleDegrees(0)
        p=fp.GetPosition();x,y=pcbnew.ToMM(p.x),pcbnew.ToMM(p.y)
        candidates=[(pcbnew.ToMM(old.x),pcbnew.ToMM(old.y))]
        candidates.extend((x+dx,y+dy) for dy in (-2.5,2.5,-3.5,3.5,-5,5,-7,7) for dx in (0,-2,2,-4,4,-6,6))
        found=False
        for xx,yy in candidates:
            ref.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(xx),pcbnew.FromMM(yy)));box=ref.GetBoundingBox()
            if min(box.GetLeft(),box.GetTop())<pcbnew.FromMM(1) or box.GetRight()>pcbnew.FromMM(maxx) or box.GetBottom()>pcbnew.FromMM(maxy):continue
            if any(box.Intersects(obstacle) for obstacle in obstacles):continue
            if any(box.Intersects(text.GetBoundingBox().GetInflated(pcbnew.FromMM(.15))) for name,text in texts.items() if name!=fp.GetReference()):continue
            found=True
            if ref.GetPosition()!=old:moved.append(fp.GetReference())
            break
        if not found:raise RuntimeError('No clear label position for '+fp.GetReference())
    pcbnew.SaveBoard(str(path),board);print('Moved reference labels:',', '.join(moved))


if __name__=='__main__':main()
