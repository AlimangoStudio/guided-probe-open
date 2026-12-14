"""Controller-only development reroute with ground priority and native validation."""
from pathlib import Path
import sys,pcbnew,math,json
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT));from route_controller_returns import Incremental
sys.path.insert(0,str(ROOT.parent/'stage-D'));from native_libraries import balanced

def main():
    path=ROOT/'electronics/controller/controller.kicad_pcb';text=path.read_text()
    for marker in ('(segment','(via','(zone'):
        while marker in text:
            start=text.index(marker);chunk=balanced(text,start);text=text[:start]+text[start+len(chunk):]
    path.write_text(text);b=pcbnew.LoadBoard(str(path));r=Incremental(b,140,100)
    fanout={};escape_vias=[]
    for p in r.pads:
        if p['ref'] not in ('J1','J2') or p['net']<=0 or b.FindNet(p['net']).GetNetname().startswith('unconnected-'):continue
        x=30. if p['ref']=='J1' else 65.5;y=p['y'];net=p['net']
        r.segment((p['x'],y),(x,y),0,net)
        via=pcbnew.PCB_VIA(b);via.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(x),pcbnew.FromMM(y)))
        via.SetWidth(pcbnew.FromMM(.6));via.SetDrill(pcbnew.FromMM(.3));via.SetLayerPair(pcbnew.F_Cu,pcbnew.B_Cu);via.SetNetCode(net);b.Add(via)
        for layer in (0,1):r.rect(layer,x,y,.62,.62,net)
        fanout[(p['ref'],p['pin'])]=dict(p,x=x,y=y,w=.6,h=.6);escape_vias.append((x,y))
    old_via_free=r.via_free
    r.via_free=lambda n,net: old_via_free(n,net) and all(math.hypot(n[0]*.25-x,n[1]*.25-y)>.65 for x,y in escape_vias)
    groups={}
    for p in r.pads:
        if p['net']>0 and not b.FindNet(p['net']).GetNetname().startswith('unconnected-'):groups.setdefault(p['net'],[]).append(fanout.get((p['ref'],p['pin']),p))
    gnd=b.FindNet('/CTRL_0').GetNetCode();report=[]
    priorities=['/CTRL_0','/CTRL_3V3','/HEARTBEAT','/GUARD_OK','/STOP_OK','/SOURCE_REQ','/LOAD_REQ','/EXCITE_REQ']
    for net,ps in sorted(groups.items(),key=lambda item:(priorities.index(b.FindNet(item[0]).GetNetname()) if b.FindNet(item[0]).GetNetname() in priorities else 99,len(item[1]))):
        if len(ps)<2:continue
        joined=[ps[0]];pending=ps[1:];failed=[]
        while pending:
            pairs=sorted(((a,c) for a in joined for c in pending),key=lambda ac:math.hypot(ac[0]['x']-ac[1]['x'],ac[0]['y']-ac[1]['y']))
            success=False
            for a,c in pairs[:6]:
                for z in ((0,1) if a['through'] else (0,)):
                    a['start_layer']=z;route=r.search(a,c,net)
                    if route:r.commit(route,a,c,net);joined.append(c);pending.remove(c);success=True;break
                if success:break
            if not success:failed=[p['ref']+'.'+str(p['pin']) for p in pending];break
        report.append({'net':b.FindNet(net).GetNetname(),'pads':len(ps),'connected_tree_edges':len(joined)-1,'unrouted_pads':failed})
        print(report[-1]['net'],len(failed),'remaining',flush=True)
    pcbnew.SaveBoard(str(path),b)
    (path.parent/'reroute-attempt.json').write_text(json.dumps({'nets':report,'native_DRC_required':True,'fabrication_released':False},indent=2))

if __name__=='__main__':main()
