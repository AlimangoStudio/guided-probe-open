"""Route the two actual stranded controller ground pads; native DRC required."""
from pathlib import Path
import sys,heapq,math,json,pcbnew
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'stage-D'))
import route_development as grid
grid.WIDTH=.2

class Incremental(grid.Router):
    def via_free(self,node,net):
        x,y,z=node
        if any(p['through'] and math.hypot(x*grid.GRID-p['x'],y*grid.GRID-p['y'])<1.1 for p in self.pads):return False
        return super().via_free(node,net)
    def search(self,a,b,net):
        start=(round(a['x']/grid.GRID),round(a['y']/grid.GRID),a.get('start_layer',0))
        goals={(round(b['x']/grid.GRID),round(b['y']/grid.GRID),z) for z in ((0,1) if b['through'] else (0,))}
        if not self.free(start,net):return None
        def h(n):return min(abs(n[0]-g[0])+abs(n[1]-g[1])+(10 if n[2]!=g[2] else 0) for g in goals)
        queue=[(h(start),0,start)];best={start:0};parent={};visits=0
        while queue:
            _,cost,n=heapq.heappop(queue)
            if best.get(n)!=cost:continue
            if n in goals:
                path=[n]
                while n!=start:n=parent[n];path.append(n)
                return path[::-1]
            visits+=1
            if visits>50000:return None
            x,y,z=n;choices=[((x+dx,y+dy,z),1) for dx,dy in ((1,0),(-1,0),(0,1),(0,-1))]
            if self.via_free(n,net):choices.append(((x,y,1-z),12))
            for nxt,w in choices:
                if not self.free(nxt,net):continue
                c=cost+w
                if c<best.get(nxt,math.inf):best[nxt]=c;parent[nxt]=n;heapq.heappush(queue,(c+h(nxt),c,nxt))
        return None

def main():
    path=ROOT/'electronics/controller/controller.kicad_pcb';b=pcbnew.LoadBoard(str(path));r=Incremental(b,140,100)
    for t in b.GetTracks():
        net=t.GetNetCode()
        if isinstance(t,pcbnew.PCB_VIA):
            p=t.GetPosition();x,y=pcbnew.ToMM(p.x),pcbnew.ToMM(p.y);radius=pcbnew.ToMM(t.GetWidth(pcbnew.F_Cu))/2+.32
            for z in (0,1):r.rect(z,x,y,radius,radius,net)
        else:
            a=t.GetStart();c=t.GetEnd();aa=(pcbnew.ToMM(a.x),pcbnew.ToMM(a.y));bb=(pcbnew.ToMM(c.x),pcbnew.ToMM(c.y))
            z=0 if t.GetLayer()==pcbnew.F_Cu else 1;count=max(1,math.ceil(math.dist(aa,bb)/.1));radius=pcbnew.ToMM(t.GetWidth())/2+.32
            for k in range(count+1):r.rect(z,aa[0]+(bb[0]-aa[0])*k/count,aa[1]+(bb[1]-aa[1])*k/count,radius,radius,net)
    # Conservative rectangular keepouts may overlap an already DRC-valid pad's
    # interior. Existing copper itself is a legal start/finish, not new clearance.
    gnd=b.FindNet('/CTRL_0').GetNetCode()
    for p in r.pads:
        if p['net']!=gnd:continue
        for z in ((0,1) if p['through'] else (0,)):
            for x in range(math.ceil((p['x']-p['w']/2+.05)/grid.GRID),math.floor((p['x']+p['w']/2-.05)/grid.GRID)+1):
                for y in range(math.ceil((p['y']-p['h']/2+.05)/grid.GRID),math.floor((p['y']+p['h']/2-.05)/grid.GRID)+1):r.cells[z][(x,y)]=gnd
    results=[]
    for ref,pin in (('R8',2),('J2',1)):
        a=next(p for p in r.pads if p['ref']==ref and p['pin']==str(pin)) if any(p['pin']==str(pin) and p['ref']==ref for p in r.pads) else next(p for p in r.pads if p['ref']==ref and str(p['pin'])==str(pin))
        targets=[p for p in r.pads if p['net']==a['net'] and p['through'] and (p['ref'],str(p['pin']))!=('J2','1')]
        targets.sort(key=lambda p:math.hypot(p['x']-a['x'],p['y']-a['y']))
        success=False
        for layer in ((0,1) if a['through'] else (0,)):
            for target in targets[:3]:
                a['start_layer']=layer;route=r.search(a,target,a['net'])
                if route:
                    r.commit(route,a,target,a['net']);success=True;break
            if success:break
        results.append({'pad':ref+'.'+str(pin),'routed':success})
    pcbnew.ZONE_FILLER(b).Fill(b.Zones());pcbnew.SaveBoard(str(path),b)
    (path.parent/'incremental-return-routing.json').write_text(json.dumps(results,indent=2));print(json.dumps(results,indent=2))

if __name__=='__main__':main()
