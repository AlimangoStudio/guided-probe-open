"""Clear local routing congestion and escape two monitor inputs before rerouting."""
from pathlib import Path
from datetime import datetime,timezone
import shutil,sys
import pcbnew
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'stage-D'))
from native_libraries import balanced


def main():
    path=ROOT/'electronics/load_monitor/load_monitor.kicad_pcb'
    shutil.copy2(path,ROOT/'backups'/('monitor-escape-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')+'.kicad_pcb'))
    board=pcbnew.LoadBoard(str(path));regions=((24,33.5,31,41),(74,62,84,69))
    text=path.read_text()
    for item in board.GetTracks():
        box=item.GetBoundingBox()
        if any(box.GetRight()>=pcbnew.FromMM(x0) and box.GetLeft()<=pcbnew.FromMM(x1)
               and box.GetBottom()>=pcbnew.FromMM(y0) and box.GetTop()<=pcbnew.FromMM(y1)
               for x0,y0,x1,y1 in regions):
            ident=item.m_Uuid.AsString();marker=text.index(ident)
            start=text.rfind('(via' if isinstance(item,pcbnew.PCB_VIA) else '(segment',0,marker)
            chunk=balanced(text,start)
            if ident not in chunk:raise ValueError('Copper removal scope mismatch')
            text=text[:start]+text[start+len(chunk):]
    path.write_text(text);board=pcbnew.LoadBoard(str(path))
    fps={f.GetReference():f for f in board.GetFootprints()}
    for ref,pin,x in (('U2','4',25.75),('U7','5',81.6)):
        pad=next(p for p in fps[ref].Pads() if p.GetNumber()==pin);pos=pad.GetPosition()
        end=pcbnew.VECTOR2I(pcbnew.FromMM(x),pos.y)
        track=pcbnew.PCB_TRACK(board);track.SetStart(pos);track.SetEnd(end)
        track.SetLayer(pcbnew.F_Cu);track.SetWidth(pcbnew.FromMM(.2));track.SetNetCode(pad.GetNetCode());board.Add(track)
        via=pcbnew.PCB_VIA(board);via.SetPosition(end);via.SetWidth(pcbnew.FromMM(.6))
        via.SetDrill(pcbnew.FromMM(.3));via.SetLayerPair(pcbnew.F_Cu,pcbnew.B_Cu);via.SetNetCode(pad.GetNetCode());board.Add(via)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones());pcbnew.SaveBoard(str(path),board)
    print('Local input escapes added; native checks and reconnection required.')


if __name__=='__main__':main()
