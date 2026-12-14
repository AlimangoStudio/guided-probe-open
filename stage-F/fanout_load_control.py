"""Escape every load-loop amplifier terminal before reconnecting signal copper."""
from pathlib import Path
from datetime import datetime,timezone
import shutil,sys
import pcbnew
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'stage-D'))
from native_libraries import balanced


def main():
    path=ROOT/'electronics/load_cc/load_cc.kicad_pcb'
    shutil.copy2(path,ROOT/'backups'/('load-control-fanout-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')+'.kicad_pcb'))
    board=pcbnew.LoadBoard(str(path));text=path.read_text()
    for item in board.GetTracks():
        # Never cut the explicit B.Cu power network.
        if not isinstance(item,pcbnew.PCB_VIA) and item.GetLayer()==pcbnew.B_Cu:continue
        box=item.GetBoundingBox()
        if not any(box.GetRight()>=pcbnew.FromMM(x-5) and box.GetLeft()<=pcbnew.FromMM(x+5)
                   and box.GetBottom()>=pcbnew.FromMM(42) and box.GetTop()<=pcbnew.FromMM(49) for x in (30,65)):continue
        ident=item.m_Uuid.AsString();marker=text.index(ident)
        start=text.rfind('(via' if isinstance(item,pcbnew.PCB_VIA) else '(segment',0,marker)
        chunk=balanced(text,start)
        if ident not in chunk:raise ValueError('Copper removal scope mismatch')
        text=text[:start]+text[start+len(chunk):]
    path.write_text(text);board=pcbnew.LoadBoard(str(path));fps={f.GetReference():f for f in board.GetFootprints()}
    offsets={'1':(-3.5,-1.5),'2':(-2.5,0),'3':(-3.5,1.5),'4':(3.5,1.5),'5':(3.5,-1.5)}
    for ref,x in (('U1',30),('U2',65)):
        for pad in fps[ref].Pads():
            dx,dy=offsets[pad.GetNumber()];end=pcbnew.VECTOR2I(pcbnew.FromMM(x+dx),pcbnew.FromMM(45+dy))
            track=pcbnew.PCB_TRACK(board);track.SetStart(pad.GetPosition());track.SetEnd(end)
            track.SetLayer(pcbnew.F_Cu);track.SetWidth(pcbnew.FromMM(.2));track.SetNetCode(pad.GetNetCode());board.Add(track)
            via=pcbnew.PCB_VIA(board);via.SetPosition(end);via.SetWidth(pcbnew.FromMM(.6))
            via.SetDrill(pcbnew.FromMM(.3));via.SetLayerPair(pcbnew.F_Cu,pcbnew.B_Cu);via.SetNetCode(pad.GetNetCode());board.Add(via)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones());pcbnew.SaveBoard(str(path),board)
    print('Load-loop amplifier escapes added; native checks required.')


if __name__=='__main__':main()
