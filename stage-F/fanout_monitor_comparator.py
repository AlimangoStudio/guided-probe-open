"""Stagger all comparator escapes together so adjacent pins remain accessible."""
from pathlib import Path
from datetime import datetime,timezone
import shutil,sys
import pcbnew
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'stage-D'))
from native_libraries import balanced


def main():
    path=ROOT/'electronics/load_monitor/load_monitor.kicad_pcb'
    shutil.copy2(path,ROOT/'backups'/('monitor-comparator-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')+'.kicad_pcb'))
    board=pcbnew.LoadBoard(str(path));text=path.read_text()
    for item in board.GetTracks():
        box=item.GetBoundingBox()
        if box.GetRight()<pcbnew.FromMM(72) or box.GetLeft()>pcbnew.FromMM(85) or box.GetBottom()<pcbnew.FromMM(62) or box.GetTop()>pcbnew.FromMM(69):continue
        ident=item.m_Uuid.AsString();marker=text.index(ident)
        start=text.rfind('(via' if isinstance(item,pcbnew.PCB_VIA) else '(segment',0,marker)
        chunk=balanced(text,start)
        if ident not in chunk:raise ValueError('Removal scope mismatch')
        text=text[:start]+text[start+len(chunk):]
    path.write_text(text);board=pcbnew.LoadBoard(str(path));fp=next(f for f in board.GetFootprints() if f.GetReference()=='U7')
    ends={'1':(74.5,63.8),'2':(73.5,64.675),'3':(74.5,65.5),'4':(73.5,66.2),
          '8':(81.5,63.8),'7':(82.5,64.675),'6':(81.5,65.5),'5':(82.5,66.2)}
    for pad in fp.Pads():
        x,y=ends[pad.GetNumber()];end=pcbnew.VECTOR2I(pcbnew.FromMM(x),pcbnew.FromMM(y))
        track=pcbnew.PCB_TRACK(board);track.SetStart(pad.GetPosition());track.SetEnd(end)
        track.SetLayer(pcbnew.F_Cu);track.SetWidth(pcbnew.FromMM(.2));track.SetNetCode(pad.GetNetCode());board.Add(track)
        via=pcbnew.PCB_VIA(board);via.SetPosition(end);via.SetWidth(pcbnew.FromMM(.6))
        via.SetDrill(pcbnew.FromMM(.3));via.SetLayerPair(pcbnew.F_Cu,pcbnew.B_Cu);via.SetNetCode(pad.GetNetCode());board.Add(via)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones());pcbnew.SaveBoard(str(path),board)
    print('Comparator escape fanout added; native checks required.')


if __name__=='__main__':main()
