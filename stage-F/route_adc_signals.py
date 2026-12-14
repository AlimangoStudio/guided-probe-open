"""Incremental outer-layer routing from native ADC airwires; retain In1 ground.

Preserves existing local analog routes. Saves each successful connection and
uses bounded searches so impossible endpoints cannot monopolize the router.
Native DRC remains authoritative and no electrical accuracy is implied.
"""
from pathlib import Path
from datetime import datetime,timezone
import heapq,math,json,time,shutil,argparse,hashlib
import pcbnew
from route_hmi import HmiRouter,grid

ROOT=Path(__file__).resolve().parent


class AdcRouter(HmiRouter):
    def __init__(self,board):
        edge=board.GetBoardEdgesBoundingBox()
        super().__init__(board,max(100,pcbnew.ToMM(edge.GetWidth())),max(80,pcbnew.ToMM(edge.GetHeight())))
        self.cells=[{},{},{}] # F.Cu, B.Cu, In2.Cu; In1.Cu stays ground-only.
        # Native bounding boxes account for rotated capacitor footprints.
        for fp in board.GetFootprints():
            for pad in fp.Pads():
                box=pad.GetBoundingBox();pos=box.GetCenter()
                for z in ((0,1,2) if pad.GetAttribute()!=pcbnew.PAD_ATTRIB_SMD else (0,)):
                    self.rect(z,pcbnew.ToMM(pos.x),pcbnew.ToMM(pos.y),
                        pcbnew.ToMM(box.GetWidth())/2+grid.WIDTH/2+grid.CLEAR,
                        pcbnew.ToMM(box.GetHeight())/2+grid.WIDTH/2+grid.CLEAR,pad.GetNetCode() or -1)
        for item in board.GetTracks():
            if isinstance(item,pcbnew.PCB_VIA):
                p=item.GetPosition();x,y=pcbnew.ToMM(p.x),pcbnew.ToMM(p.y)
                radius=pcbnew.ToMM(item.GetWidth(pcbnew.F_Cu))/2+grid.WIDTH/2+grid.CLEAR
                for z in (0,1,2):self.rect(z,x,y,radius,radius,item.GetNetCode())
                self.holes.append((x,y,pcbnew.ToMM(item.GetDrillValue())/2))
            else:
                a,b=item.GetStart(),item.GetEnd();a=(pcbnew.ToMM(a.x),pcbnew.ToMM(a.y));b=(pcbnew.ToMM(b.x),pcbnew.ToMM(b.y))
                n=max(1,math.ceil(math.dist(a,b)/grid.GRID));radius=pcbnew.ToMM(item.GetWidth())/2+grid.WIDTH/2+grid.CLEAR
                z=0 if item.GetLayer()==pcbnew.F_Cu else (2 if item.GetLayer()==pcbnew.In2_Cu else 1)
                for k in range(n+1):self.rect(z,a[0]+(b[0]-a[0])*k/n,a[1]+(b[1]-a[1])*k/n,radius,radius,item.GetNetCode())

    def via_free(self,node,net):
        if not super().via_free(node,net):return False
        radius=math.ceil((grid.VIA_D-grid.WIDTH)/2/grid.GRID)
        return all(self.free((node[0]+dx,node[1]+dy,z),net)
                   for z in (0,1,2) for dx in range(-radius,radius+1) for dy in range(-radius,radius+1))

    def segment(self,a,b,z,net):
        if a==b:return
        track=pcbnew.PCB_TRACK(self.board)
        track.SetStart(pcbnew.VECTOR2I(pcbnew.FromMM(a[0]),pcbnew.FromMM(a[1])))
        track.SetEnd(pcbnew.VECTOR2I(pcbnew.FromMM(b[0]),pcbnew.FromMM(b[1])))
        track.SetLayer((pcbnew.F_Cu,pcbnew.B_Cu,pcbnew.In2_Cu)[z]);track.SetWidth(pcbnew.FromMM(grid.WIDTH));track.SetNetCode(net);self.board.Add(track)
        n=max(1,math.ceil(math.dist(a,b)/(grid.GRID/2)))
        for k in range(n+1):self.rect(z,a[0]+(b[0]-a[0])*k/n,a[1]+(b[1]-a[1])*k/n,grid.WIDTH+grid.CLEAR,grid.WIDTH+grid.CLEAR,net)

    def search_pair(self,a,b,net):
        layers=getattr(self,'routing_layers',(0,1,2))
        starts=[(round(a['x']/grid.GRID),round(a['y']/grid.GRID),z) for z in a['layers'] if z in layers]
        goals={(round(b['x']/grid.GRID),round(b['y']/grid.GRID),z) for z in b['layers'] if z in layers}
        starts=[n for n in starts if self.free(n,net)];goals={n for n in goals if self.free(n,net)}
        if not starts or not goals:return None
        def h(n):return min(abs(n[0]-g[0])+abs(n[1]-g[1])+(12 if n[2]!=g[2] else 0) for g in goals)
        queue=[];best={};parent={}
        for n in starts:best[n]=0;heapq.heappush(queue,(1.1*h(n),0,n))
        deadline=time.monotonic()+getattr(self,'search_seconds',1.5);visits=0
        while queue:
            _,negative_cost,n=heapq.heappop(queue);cost=-negative_cost
            if best.get(n)!=cost:continue
            if n in goals:
                path=[n]
                while n in parent:n=parent[n];path.append(n)
                return path[::-1]
            visits+=1
            if visits>getattr(self,'max_visits',22000) or (visits%128==0 and time.monotonic()>deadline):return None
            x,y,z=n
            candidates=[((x+dx,y+dy,z),1) for dx,dy in ((1,0),(-1,0),(0,1),(0,-1))]
            if self.via_free(n,net):candidates.extend(((x,y,zz),16) for zz in layers if zz!=z)
            for nxt,w in candidates:
                if not self.free(nxt,net):continue
                score=cost+w
                if score<best.get(nxt,math.inf):
                    best[nxt]=score;parent[nxt]=n;heapq.heappush(queue,(score+1.1*h(nxt),-score,nxt))
        return None

    def commit_pair(self,path,a,b,net):
        first,last=path[0],path[-1]
        self.segment((a['x'],a['y']),(first[0]*grid.GRID,first[1]*grid.GRID),first[2],net)
        i=0
        while i<len(path)-1:
            x,y,z=path[i];j=i+1
            if path[j][2]!=z:
                via=pcbnew.PCB_VIA(self.board);via.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(x*grid.GRID),pcbnew.FromMM(y*grid.GRID)))
                via.SetWidth(pcbnew.FromMM(grid.VIA_D));via.SetDrill(pcbnew.FromMM(grid.VIA_DRILL));via.SetLayerPair(pcbnew.F_Cu,pcbnew.B_Cu);via.SetNetCode(net);self.board.Add(via)
                self.holes.append((x*grid.GRID,y*grid.GRID,grid.VIA_DRILL/2))
                for zz in (0,1,2):self.rect(zz,x*grid.GRID,y*grid.GRID,.62,.62,net)
            else:
                dx,dy=path[j][0]-x,path[j][1]-y
                while j+1<len(path) and path[j+1][2]==z and (path[j+1][0]-path[j][0],path[j+1][1]-path[j][1])==(dx,dy):j+=1
                self.segment((x*grid.GRID,y*grid.GRID),(path[j][0]*grid.GRID,path[j][1]*grid.GRID),z,net)
            i=j
        self.segment((last[0]*grid.GRID,last[1]*grid.GRID),(b['x'],b['y']),last[2],net)


def endpoints(item):
    if isinstance(item,pcbnew.PAD):
        positions=[item.GetPosition()];layers=(0,1,2) if item.GetAttribute()!=pcbnew.PAD_ATTRIB_SMD else (0,)
    elif isinstance(item,pcbnew.PCB_VIA):positions=[item.GetPosition()];layers=(0,1,2)
    else:positions=[item.GetStart(),item.GetEnd()];layers=(0,) if item.GetLayer()==pcbnew.F_Cu else ((2,) if item.GetLayer()==pcbnew.In2_Cu else (1,))
    return [dict(x=pcbnew.ToMM(p.x),y=pcbnew.ToMM(p.y),layers=layers) for p in positions]


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--grid',type=float,default=.125)
    parser.add_argument('--board',choices=('meter_adc_four_layer','fault_latch','load_monitor','load_cc'),default='meter_adc_four_layer')
    parser.add_argument('--seconds',type=float,default=1.5);parser.add_argument('--visits',type=int,default=22000);args=parser.parse_args()
    name=args.board;folder=ROOT/'electronics'/name;path=folder/(name+'.kicad_pcb')
    report=ROOT/'native-checks'/name/'drc.json'
    data=json.loads(report.read_text())
    summary=json.loads((report.parent/'summary.json').read_text())
    if next(r for r in summary if r['check']=='drc')['input_sha256']!=hashlib.sha256(path.read_bytes()).hexdigest():
        raise RuntimeError('Refresh native DRC before routing changed copper')
    board=pcbnew.LoadBoard(str(path));items={p.m_Uuid.AsString():p for f in board.GetFootprints() for p in f.Pads()}
    padkeys={p.m_Uuid.AsString():(f.GetReference(),p.GetNumber()) for f in board.GetFootprints() for p in f.Pads()}
    items.update({t.m_Uuid.AsString():t for t in board.GetTracks()})
    def low_current_spur(item):
        return isinstance(item,pcbnew.PAD) and padkeys[item.m_Uuid.AsString()] in (
            ('R31','2'),('R32','2'),('Q5','2'),('Q6','2'))
    if name=='load_cc':
        for row in data['unconnected_items']:
            a,b=(items.get(i['uuid']) for i in row['items'])
            if a is None or b is None:continue
            if a.GetNetname() in ('/LOAD_DRAIN','/SHUNT_A','/SHUNT_B') and not any(low_current_spur(i) for i in (a,b)):
                raise RuntimeError('Repair explicit high-current routing; do not autoroute power with signal widths')
    backup=ROOT/'backups'/('adc-signals-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')+'.kicad_pcb');shutil.copy2(path,backup)
    grid.GRID=args.grid;grid.WIDTH=.2;router=AdcRouter(board);router.search_seconds=args.seconds;router.max_visits=args.visits;results=[]
    if board.GetCopperLayerCount()==2:router.routing_layers=(0,1)
    if name=='load_cc':router.routing_layers=(0,2) # Preserve B.Cu power paths and In1 ground.
    def priority(row):
        desc=' '.join(i['description'] for i in row['items'])
        return (0 if any(n in desc for n in ('ADC_RESET','ADC_START')) else
                (1 if any(n in desc for n in ('CAPP','CAPN','ADC_V','REF_2V5','INTERNAL_REF')) else 2),len(desc))
    for row in sorted(data['unconnected_items'],key=priority):
        a,b=(items.get(i['uuid']) for i in row['items'])
        if a is None or b is None:continue
        if a.GetNetCode()!=b.GetNetCode():raise RuntimeError('Airwire endpoints differ in net')
        if name=='load_cc' and a.GetNetname() in ('/SHUNT_A','/SHUNT_B'):
            # Only the gate-source resistor and gate-clamp source use this
            # signal-width spur. Start at the MOSFET's source PTH pad rather
            # than trying to route from the protected B.Cu power trunk.
            powerref='Q1' if a.GetNetname()=='/SHUNT_A' else 'Q2'
            powerpad=next(p for f in board.GetFootprints() if f.GetReference()==powerref for p in f.Pads() if p.GetNumber()=='3')
            signal=a if low_current_spur(a) else b
            a,b=powerpad,signal
        pairs=sorted(((x,y) for x in endpoints(a) for y in endpoints(b)),key=lambda p:math.hypot(p[0]['x']-p[1]['x'],p[0]['y']-p[1]['y']))
        pairs=pairs+[(y,x) for x,y in pairs]
        ok=False
        for x,y in pairs:
            route=router.search_pair(x,y,a.GetNetCode())
            if route:
                router.commit_pair(route,x,y,a.GetNetCode());ok=True;break
        results.append(dict(net=a.GetNetname(),routed=ok))
        if ok:pcbnew.SaveBoard(str(path),board)
        print(a.GetNetname(), 'routed' if ok else 'needs further routing',flush=True)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones());pcbnew.SaveBoard(str(path),board)
    (folder/'signal-routing-attempt.json').write_text(json.dumps(dict(results=results,native_checks_required=True,fabrication_released=False),indent=2))


if __name__=='__main__':main()
