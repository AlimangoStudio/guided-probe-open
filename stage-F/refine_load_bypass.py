"""Place/load-loop bypass capacitors locally and connect them to the ground plane."""
from pathlib import Path
from datetime import datetime,timezone
import shutil,sys,math
import pcbnew
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'stage-D'))
from native_libraries import balanced


def main():
    path=ROOT/'electronics/load_cc/load_cc.kicad_pcb'
    shutil.copy2(path,ROOT/'backups'/('load-local-bypass-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')+'.kicad_pcb'))
    board=pcbnew.LoadBoard(str(path));fps={f.GetReference():f for f in board.GetFootprints()}
    sites=[]
    for cap in ('C3','C4'):
        for pad in fps[cap].Pads():
            pos=pad.GetPosition();sites.append(pos)
            if pad.GetNumber()=='2':sites.append(pcbnew.VECTOR2I(pos.x+pcbnew.FromMM(1.4),pos.y))
    text=path.read_text()
    for item in board.GetTracks():
        ends=[item.GetPosition()] if isinstance(item,pcbnew.PCB_VIA) else [item.GetStart(),item.GetEnd()]
        if not any(math.hypot(p.x-s.x,p.y-s.y)<pcbnew.FromMM(.001) for p in ends for s in sites):continue
        ident=item.m_Uuid.AsString();marker=text.index(ident)
        start=text.rfind('(via' if isinstance(item,pcbnew.PCB_VIA) else '(segment',0,marker)
        chunk=balanced(text,start)
        if ident not in chunk:raise ValueError('Bypass copper removal scope mismatch')
        text=text[:start]+text[start+len(chunk):]
    path.write_text(text);board=pcbnew.LoadBoard(str(path));fps={f.GetReference():f for f in board.GetFootprints()}
    for amp,cap,x in (('U1','C3',33.1),('U2','C4',68.1)):
        fp=fps[cap];fp.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(x),pcbnew.FromMM(42.1)));fp.SetOrientationDegrees(0)
        positive=next(p for p in fp.Pads() if p.GetNumber()=='1')
        negative=next(p for p in fp.Pads() if p.GetNumber()=='2')
        supply=next(p for p in fps[amp].Pads() if p.GetNumber()=='5')
        for pad,end in ((positive,supply.GetPosition()),
                        (negative,pcbnew.VECTOR2I(negative.GetPosition().x+pcbnew.FromMM(1.4),negative.GetPosition().y))):
            track=pcbnew.PCB_TRACK(board);track.SetStart(pad.GetPosition());track.SetEnd(end)
            track.SetWidth(pcbnew.FromMM(.2));track.SetLayer(pcbnew.F_Cu);track.SetNetCode(pad.GetNetCode());board.Add(track)
            if pad==negative:
                via=pcbnew.PCB_VIA(board);via.SetPosition(end);via.SetWidth(pcbnew.FromMM(.6))
                via.SetDrill(pcbnew.FromMM(.3));via.SetLayerPair(pcbnew.F_Cu,pcbnew.B_Cu);via.SetNetCode(pad.GetNetCode());board.Add(via)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones());pcbnew.SaveBoard(str(path),board)
    print('Local bypass paths added; trim stale branches and run native checks.')


if __name__=='__main__':main()
