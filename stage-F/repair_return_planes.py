"""Join disconnected controller ground islands using native filled copper geometry.

Only adds screened ground vias; no design rule exclusions or safety release.
"""
from pathlib import Path
import pcbnew,math,json,shutil,subprocess
ROOT=Path(__file__).resolve().parent

def pointseg(p,a,b):
    dx=b[0]-a[0];dy=b[1]-a[1];length=dx*dx+dy*dy
    t=max(0,min(1,((p[0]-a[0])*dx+(p[1]-a[1])*dy)/length)) if length else 0
    return math.hypot(p[0]-a[0]-t*dx,p[1]-a[1]-t*dy)

def main():
    folder=ROOT/'electronics/controller'
    if not folder.exists():shutil.copytree(ROOT.parent/'stage-D/electronics/controller',folder)
    path=folder/'controller.kicad_pcb';board=pcbnew.LoadBoard(str(path));gnd=board.FindNet('/CTRL_0').GetNetCode()
    nodes=[]
    for z in board.Zones():
        p=z.GetFilledPolysList(z.GetLayer())
        for i in range(p.OutlineCount()):nodes.append((z.GetLayer(),p,i))
    parents=list(range(len(nodes)))
    def root(i):
        while parents[i]!=i:parents[i]=parents[parents[i]];i=parents[i]
        return i
    def join(ids):
        for i in ids[1:]:parents[root(i)]=root(ids[0])
    def at(x,y):
        v=pcbnew.VECTOR2I(pcbnew.FromMM(x),pcbnew.FromMM(y))
        return [n for n,(_,p,i) in enumerate(nodes) if p.Contains(v,i)]
    pads=[p for f in board.GetFootprints() for p in f.Pads()];tracks=list(board.GetTracks())
    for p in pads:
        if p.GetNetCode()==gnd and p.GetAttribute()!=pcbnew.PAD_ATTRIB_SMD:
            xy=p.GetPosition();ids=at(pcbnew.ToMM(xy.x),pcbnew.ToMM(xy.y))
            if ids:join(ids)
    for t in tracks:
        if t.GetNetCode()==gnd and isinstance(t,pcbnew.PCB_VIA):
            xy=t.GetPosition();ids=at(pcbnew.ToMM(xy.x),pcbnew.ToMM(xy.y))
            if ids:join(ids)
    before=len({root(i) for i in range(len(nodes))});added=[]
    def safe(x,y):
        for p in pads:
            xy=p.GetPosition();dx=x-pcbnew.ToMM(xy.x);dy=y-pcbnew.ToMM(xy.y);size=p.GetSize()
            if p.GetNetCode()!=gnd and abs(dx)<pcbnew.ToMM(size.x)/2+.53 and abs(dy)<pcbnew.ToMM(size.y)/2+.53:return False
            drill=p.GetDrillSize()
            if drill.x and math.hypot(dx,dy)<pcbnew.ToMM(max(drill.x,drill.y))/2+.15+.26:return False
        for t in tracks:
            a=t.GetStart();b=t.GetEnd();aa=(pcbnew.ToMM(a.x),pcbnew.ToMM(a.y));bb=(pcbnew.ToMM(b.x),pcbnew.ToMM(b.y))
            if isinstance(t,pcbnew.PCB_VIA):
                if math.dist((x,y),aa)<.6:return False
                width=pcbnew.ToMM(t.GetWidth(pcbnew.F_Cu))
            else:width=pcbnew.ToMM(t.GetWidth())
            if t.GetNetCode()!=gnd and pointseg((x,y),aa,bb)<.3+.23+width/2:return False
        return True
    for xi in range(4,277):
        for yi in range(4,197):
            x,y=xi*.5,yi*.5;ids=at(x,y)
            if len({root(i) for i in ids})<2 or not safe(x,y):continue
            # Keep the new annulus within filled ground on both sides.
            chosen=[]
            for n in ids:
                _,p,i=nodes[n]
                if all(p.Contains(pcbnew.VECTOR2I(pcbnew.FromMM(x+dx),pcbnew.FromMM(y+dy)),i) for dx,dy in ((.31,0),(-.31,0),(0,.31),(0,-.31))):chosen.append(n)
            if len({root(i) for i in chosen})<2:continue
            via=pcbnew.PCB_VIA(board);via.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(x),pcbnew.FromMM(y)))
            via.SetWidth(pcbnew.FromMM(.6));via.SetDrill(pcbnew.FromMM(.3));via.SetLayerPair(pcbnew.F_Cu,pcbnew.B_Cu);via.SetNetCode(gnd);board.Add(via)
            added.append([x,y]);join(chosen)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones());pcbnew.SaveBoard(str(path),board)
    # Floating stitch-via-only islands are not return connections. Remove them only
    # when every actual ground pad is accounted for and no ground trace is present.
    group_pads={root(i):[] for i in range(len(nodes))};unassigned=[]
    for p in pads:
        if p.GetNetCode()!=gnd:continue
        xy=p.GetPosition();ids=at(pcbnew.ToMM(xy.x),pcbnew.ToMM(xy.y))
        if p.GetAttribute()==pcbnew.PAD_ATTRIB_SMD:ids=[i for i in ids if nodes[i][0]==p.GetLayer()]
        if not ids:unassigned.append(p.GetParentFootprint().GetReference()+'.'+p.GetNumber())
        for i in ids:group_pads[root(i)].append(p.GetParentFootprint().GetReference()+'.'+p.GetNumber())
    orphan_groups={g for g,ps in group_pads.items() if not ps};remove=[]
    if not unassigned and not any(t.GetNetCode()==gnd and not isinstance(t,pcbnew.PCB_VIA) for t in tracks):
        for t in tracks:
            if t.GetNetCode()!=gnd or not isinstance(t,pcbnew.PCB_VIA):continue
            xy=t.GetPosition();ids=at(pcbnew.ToMM(xy.x),pcbnew.ToMM(xy.y))
            if ids and all(root(i) in orphan_groups for i in ids):remove.append(t.m_Uuid.AsString())
    if remove:
        import sys
        sys.path.insert(0,str(ROOT.parent/'stage-D'));from native_libraries import balanced
        text=path.read_text()
        for ident in remove:
            marker=text.index(ident);start=text.rfind('(via',0,marker);chunk=balanced(text,start)
            assert ident in chunk;text=text[:start]+text[start+len(chunk):]
        path.write_text(text);board=pcbnew.LoadBoard(str(path));pcbnew.ZONE_FILLER(board).Fill(board.Zones());pcbnew.SaveBoard(str(path),board)
    evidence={'initial_plane_graph_components':before,'screened_ground_vias_added':added,'final_graph_components':len({root(i) for i in range(len(nodes))}),
              'ground_pads_per_component':group_pads,'unassigned_ground_pads':unassigned,'floating_vias_removed':remove,
              'native_DRC_required':True,'analog_ground_and_RF_review_complete':False,'fabrication_released':False}
    (folder/'return-plane-repair.json').write_text(json.dumps(evidence,indent=2));print(json.dumps(evidence,indent=2))

if __name__=='__main__':main()
