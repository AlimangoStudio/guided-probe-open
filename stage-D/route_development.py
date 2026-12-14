"""Conservative two-layer grid router for development signal boards.

Native DRC is authoritative; this is not a high-current, controlled-impedance or
precision-return-path qualification. Does not route the unqualified load power PCB.
Run using KiCad's bundled Python.
"""
from pathlib import Path
import pcbnew,math,heapq,json,time
ROOT=Path(__file__).resolve().parent
GRID=.25;WIDTH=.15;CLEAR=.22;VIA_D=.6;VIA_DRILL=.3

class Router:
    def __init__(self,board,w,h):
        self.board=board;self.nx=int(w/GRID)+1;self.ny=int(h/GRID)+1
        self.cells=[{},{}];self.pads=[];self.tracks=[];self.vias=[]
        for fp in board.GetFootprints():
            for pad in fp.Pads():
                pos=pad.GetPosition();size=pad.GetSize()
                p={'x':pcbnew.ToMM(pos.x),'y':pcbnew.ToMM(pos.y),'w':pcbnew.ToMM(size.x),'h':pcbnew.ToMM(size.y),
                   'net':pad.GetNetCode(),'through':pad.GetAttribute()!=pcbnew.PAD_ATTRIB_SMD,'ref':fp.GetReference(),'pin':pad.GetNumber()}
                self.pads.append(p)
                for layer in ((0,1) if p['through'] else (0,)):
                    self.rect(layer,p['x'],p['y'],p['w']/2+WIDTH/2+CLEAR,p['h']/2+WIDTH/2+CLEAR,p['net'] or -1)
    def rect(self,z,x,y,rx,ry,net):
        for a in range(max(0,math.ceil((x-rx)/GRID)),min(self.nx-1,math.floor((x+rx)/GRID))+1):
            for b in range(max(0,math.ceil((y-ry)/GRID)),min(self.ny-1,math.floor((y+ry)/GRID))+1):
                key=(a,b);old=self.cells[z].get(key)
                self.cells[z][key]=net if old in (None,net) else -1
    def free(self,node,net):
        x,y,z=node
        return 5<x<self.nx-6 and 5<y<self.ny-6 and self.cells[z].get((x,y)) in (None,net)
    def via_free(self,node,net):
        x,y,z=node
        # Additional radial clearance beyond trace-center keepout.
        for zz in (0,1):
            for dx in (-1,0,1):
                for dy in (-1,0,1):
                    if not self.free((x+dx,y+dy,zz),net):return False
        return True
    def search(self,a,b,net):
        start=(round(a['x']/GRID),round(a['y']/GRID),0)
        goals={(round(b['x']/GRID),round(b['y']/GRID),z) for z in ((0,1) if b['through'] else (0,))}
        if not self.free(start,net):return None
        def heuristic(n):return min(abs(n[0]-g[0])+abs(n[1]-g[1])+(8 if n[2]!=g[2] else 0) for g in goals)
        queue=[(heuristic(start),0,start)];best={start:0};parent={};visits=0
        while queue:
            _,cost,n=heapq.heappop(queue)
            if best.get(n)!=cost:continue
            if n in goals:
                result=[n]
                while n!=start:n=parent[n];result.append(n)
                return result[::-1]
            visits+=1
            if visits>150000:return None
            x,y,z=n
            choices=[((x+dx,y+dy,z),1) for dx,dy in ((1,0),(-1,0),(0,1),(0,-1))]
            if self.via_free(n,net):choices.append(((x,y,1-z),12))
            for nxt,weight in choices:
                if not self.free(nxt,net):continue
                newcost=cost+weight
                if newcost<best.get(nxt,math.inf):
                    best[nxt]=newcost;parent[nxt]=n
                    heapq.heappush(queue,(newcost+heuristic(nxt),newcost,nxt))
        return None
    def segment(self,a,b,z,net):
        if a==b:return
        t=pcbnew.PCB_TRACK(self.board);t.SetStart(pcbnew.VECTOR2I(pcbnew.FromMM(a[0]),pcbnew.FromMM(a[1])))
        t.SetEnd(pcbnew.VECTOR2I(pcbnew.FromMM(b[0]),pcbnew.FromMM(b[1])));t.SetWidth(pcbnew.FromMM(WIDTH))
        t.SetLayer(pcbnew.F_Cu if z==0 else pcbnew.B_Cu);t.SetNetCode(net);self.board.Add(t)
        length=math.dist(a,b);count=max(1,math.ceil(length/(GRID/2)))
        for k in range(count+1):
            x=a[0]+(b[0]-a[0])*k/count;y=a[1]+(b[1]-a[1])*k/count
            self.rect(z,x,y,WIDTH+CLEAR,WIDTH+CLEAR,net)
    def commit(self,route,a,b,net):
        first=route[0];last=route[-1]
        self.segment((a['x'],a['y']),(first[0]*GRID,first[1]*GRID),0,net)
        i=0
        while i<len(route)-1:
            x,y,z=route[i];j=i+1
            if route[j][2]!=z:
                via=pcbnew.PCB_VIA(self.board);via.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(x*GRID),pcbnew.FromMM(y*GRID)))
                via.SetWidth(pcbnew.FromMM(VIA_D));via.SetDrill(pcbnew.FromMM(VIA_DRILL));via.SetLayerPair(pcbnew.F_Cu,pcbnew.B_Cu);via.SetNetCode(net);self.board.Add(via)
                for zz in (0,1):self.rect(zz,x*GRID,y*GRID,VIA_D/2+CLEAR+WIDTH/2,VIA_D/2+CLEAR+WIDTH/2,net)
            else:
                dx=route[j][0]-x;dy=route[j][1]-y
                while j+1<len(route) and route[j+1][2]==z and route[j+1][0]-route[j][0]==dx and route[j+1][1]-route[j][1]==dy:j+=1
                self.segment((x*GRID,y*GRID),(route[j][0]*GRID,route[j][1]*GRID),z,net)
            i=j
        self.segment((last[0]*GRID,last[1]*GRID),(b['x'],b['y']),last[2],net)
    def run(self):
        groups={}
        for p in self.pads:
            if p['net']>0:groups.setdefault(p['net'],[]).append(p)
        required=sum(len(ps)-1 for ps in groups.values());done=0;failed=[]
        for net,ps in sorted(groups.items(),key=lambda x:len(x[1])):
            joined=[ps[0]];pending=ps[1:]
            while pending:
                pairs=sorted(((a,b) for a in joined for b in pending),key=lambda pair:math.dist((pair[0]['x'],pair[0]['y']),(pair[1]['x'],pair[1]['y'])))
                success=False
                for a,b in pairs[:8]:
                    route=self.search(a,b,net)
                    if route is not None:
                        self.commit(route,a,b,net);joined.append(b);pending.remove(b);done+=1;success=True;break
                if not success:
                    failed.extend(f"{p['ref']}.{p['pin']}" for p in pending);break
        return {'required_tree_edges':required,'routed_tree_edges':done,'failed_pads':failed,'grid_mm':GRID,
                'trace_width_mm':WIDTH,'native_DRC_required':True,'precision_return_review_complete':False,'fabrication_released':False}

def main():
    config=json.loads((ROOT/'design.json').read_text());reports=[]
    for name in ('controller','meter_adc'):
        path=ROOT/'electronics'/name/(name+'.kicad_pcb')
        from native_libraries import balanced
        text=path.read_text()
        for marker in ('(segment','(via'):
            while marker in text:
                start=text.index(marker);chunk=balanced(text,start);text=text[:start]+text[start+len(chunk):]
        path.write_text(text)
        board=pcbnew.LoadBoard(str(path))
        result=Router(board,config[name]['width'],config[name]['depth']).run();result['board']=name
        pcbnew.SaveBoard(str(path),board);reports.append(result);print(json.dumps(result),flush=True)
    (ROOT/'routing.json').write_text(json.dumps(reports,indent=2))

if __name__=='__main__':main()
