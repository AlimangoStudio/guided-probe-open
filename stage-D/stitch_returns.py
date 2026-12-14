"""Add ground-plane stitch vias after conservative geometry screening."""
from pathlib import Path
import pcbnew,math
ROOT=Path(__file__).resolve().parent

def distance(p,a,b):
    dx=b[0]-a[0];dy=b[1]-a[1];t=max(0,min(1,((p[0]-a[0])*dx+(p[1]-a[1])*dy)/(dx*dx+dy*dy))) if dx or dy else 0
    return math.hypot(p[0]-a[0]-t*dx,p[1]-a[1]-t*dy)

def main():
    for name,gnd,w,h in (('controller','CTRL_0',140,100),('meter_adc','METER_0',100,80)):
        path=ROOT/'electronics'/name/(name+'.kicad_pcb');b=pcbnew.LoadBoard(str(path));code=b.FindNet(gnd).GetNetCode()
        pads=[p for fp in b.GetFootprints() for p in fp.Pads()];tracks=list(b.GetTracks());added=0
        for x in range(10,w-5,10):
            for y in range(10,h-5,10):
                good=True
                for p in pads:
                    pos=p.GetPosition();dx=x-pcbnew.ToMM(pos.x);dy=y-pcbnew.ToMM(pos.y)
                    size=p.GetSize();rx=pcbnew.ToMM(size.x)/2;ry=pcbnew.ToMM(size.y)/2
                    if p.GetNetCode()!=code and abs(dx)<rx+.55 and abs(dy)<ry+.55:good=False;break
                    if p.GetAttribute()!=pcbnew.PAD_ATTRIB_SMD and math.hypot(dx,dy)<1.3:good=False;break
                if not good:continue
                for t in tracks:
                    if t.GetNetCode()==code:continue
                    a=t.GetStart();z=t.GetEnd()
                    tw=t.GetWidth(pcbnew.F_Cu) if isinstance(t,pcbnew.PCB_VIA) else t.GetWidth()
                    if distance((x,y),(pcbnew.ToMM(a.x),pcbnew.ToMM(a.y)),(pcbnew.ToMM(z.x),pcbnew.ToMM(z.y)))<.3+.25+pcbnew.ToMM(tw)/2:good=False;break
                if not good:continue
                via=pcbnew.PCB_VIA(b);via.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(x),pcbnew.FromMM(y)))
                via.SetWidth(pcbnew.FromMM(.6));via.SetDrill(pcbnew.FromMM(.3));via.SetLayerPair(pcbnew.F_Cu,pcbnew.B_Cu);via.SetNetCode(code);b.Add(via);added+=1
        pcbnew.ZONE_FILLER(b).Fill(b.Zones());pcbnew.SaveBoard(str(path),b)
        print(name,'ground stitch vias',added)

if __name__=='__main__':main()
