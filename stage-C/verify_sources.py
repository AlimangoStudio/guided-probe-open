"""Structural S-expression validation, not native KiCad ERC/DRC."""
from pathlib import Path
import json
import re

ROOT=Path(__file__).resolve().parent


def parse(text):
    tokens=re.findall(r'"(?:\\.|[^"\\])*"|[()]|[^\s()]+',text)
    stack=[]; root=[]; current=root
    for token in tokens:
        if token=="(":
            child=[]; current.append(child); stack.append(current); current=child
        elif token==")":
            if not stack: raise ValueError("Unbalanced close")
            current=stack.pop()
        else:
            current.append(json.loads(token) if token.startswith('"') else token)
    if stack or len(root)!=1: raise ValueError("Unbalanced document")
    return root[0]


def children(node,tag): return [x for x in node if isinstance(x,list) and x and x[0]==tag]


def verify():
    evidence=[]
    for folder in (ROOT/"electronics").iterdir():
        if not folder.is_dir(): continue
        sch=parse((folder/(folder.name+".kicad_sch")).read_text())
        board=parse((folder/(folder.name+".kicad_pcb")).read_text())
        assert sch[0]=="kicad_sch" and board[0]=="kicad_pcb"
        libraries=children(children(sch,"lib_symbols")[0],"symbol")
        for symbol in libraries:
            name=symbol[1].split(":")[-1]
            assert {s[1] for s in children(symbol,"symbol")}=={name+"_0_1",name+"_1_1"}
        instances=children(sch,"symbol"); footprints=children(board,"footprint")
        component_footprints=[fp for fp in footprints if fp[1]!="GP:M3_NPTH"]
        assert len(instances)==len(component_footprints)==len(libraries)
        nets={n[1]:n[2] for n in children(board,"net")}
        for fp in component_footprints:
            for pad in children(fp,"pad"):
                for net in children(pad,"net"): assert nets[net[1]]==net[2]
        evidence.append({"board":folder.name,"components":len(instances),"structure_parse":"PASS",
                         "native_KiCad_ERC_DRC": "NOT_RUN","fabrication_released":False})
    (ROOT/"electronics/source-structure-checks.json").write_text(json.dumps(evidence,indent=2))
    return evidence


if __name__=="__main__": print(json.dumps(verify(),indent=2))
