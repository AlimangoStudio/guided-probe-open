"""Move ADC input/reference/PGA capacitors nearer their converter terminals."""
from pathlib import Path
from datetime import datetime, timezone
import shutil,json,hashlib,sys
import pcbnew
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'stage-D'))
from native_libraries import balanced


def main():
    folder=ROOT/'electronics/meter_adc_four_layer';path=folder/'meter_adc_four_layer.kicad_pcb'
    board=pcbnew.LoadBoard(str(path));fps={f.GetReference():f for f in board.GetFootprints()}
    backup=ROOT/'backups'/('adc-analog-placement-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')+'.kicad_pcb')
    shutil.copy2(path,backup)
    ground=json.loads((folder/'ground-attachment-review.json').read_text())
    moves={'C1':(56.4,34.4,270),'C2':(56,40.9,270),'C13':(70,36.7,90),
           'C11':(74,38.325,0),'C14':(74,33,0),'C15':(74,35.6,0),
           'R12':(74,30.4,0),'R13':(74,41.2,0)}
    sites={r['pad']:r for r in ground['sites']}
    oldsites=[site['via_mm'] for key,site in sites.items() if key.split('.')[0] in moves]
    removed={}
    def matches(pos):
        return any(abs(pcbnew.ToMM(pos.x)-x)<1e-5 and abs(pcbnew.ToMM(pos.y)-y)<1e-5 for x,y in oldsites)
    for item in board.GetTracks():
        if item.GetNetname()!='/METER_0':continue
        if isinstance(item,pcbnew.PCB_VIA):
            if matches(item.GetPosition()):removed[item.m_Uuid.AsString()]='(via'
        elif matches(item.GetStart()) or matches(item.GetEnd()):removed[item.m_Uuid.AsString()]='(segment'
    text=path.read_text()
    for ident,kind in removed.items():
        marker=text.index(ident);start=text.rfind(kind,0,marker);chunk=balanced(text,start)
        if ident not in chunk:raise RuntimeError('Wrong copper removal scope')
        text=text[:start]+text[start+len(chunk):]
    path.write_text(text)
    board=pcbnew.LoadBoard(str(path));fps={f.GetReference():f for f in board.GetFootprints()}
    for ref,(x,y,angle) in moves.items():
        fp=fps[ref]
        fp.SetOrientationDegrees(angle);fp.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(x),pcbnew.FromMM(y)))
        for p in fp.Pads():
            if p.GetNetname()!='/METER_0':continue
            a=p.GetPosition();px,py=pcbnew.ToMM(a.x),pcbnew.ToMM(a.y)
            vx=px-1.4 if ref=='R13' else px+1.4
            via=pcbnew.PCB_VIA(board);via.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(vx),pcbnew.FromMM(py)))
            via.SetWidth(pcbnew.FromMM(.6));via.SetDrill(pcbnew.FromMM(.3));via.SetLayerPair(pcbnew.F_Cu,pcbnew.B_Cu);via.SetNetCode(p.GetNetCode());board.Add(via)
            track=pcbnew.PCB_TRACK(board);track.SetStart(a);track.SetEnd(via.GetPosition());track.SetLayer(pcbnew.F_Cu);track.SetWidth(pcbnew.FromMM(.2));track.SetNetCode(p.GetNetCode());board.Add(track)
            sites[ref+'.'+p.GetNumber()]['via_mm']=[vx,py]
    pcbnew.ZONE_FILLER(board).Fill(board.Zones());pcbnew.SaveBoard(str(path),board)
    sha=hashlib.sha256(path.read_bytes()).hexdigest();ground['input_sha256']=sha
    (folder/'ground-attachment-review.json').write_text(json.dumps(ground,indent=2))
    (folder/'analog-placement-review.json').write_text(json.dumps(dict(input_sha256=sha,moves=moves,
        native_checks_required=True,accuracy_qualified=False,fabrication_released=False),indent=2))
    print('Moved input filter, PGA/reference capacitors and series resistors; native review required.')


if __name__=='__main__':main()
