"""Remove only vias identified as dangling by the current native DRC report."""
from pathlib import Path
import json,sys,hashlib,argparse
import pcbnew
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'stage-D'))
from native_libraries import balanced


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--board',choices=('meter_adc_four_layer','isolation_signal','fault_latch','load_monitor'),default='meter_adc_four_layer');name=parser.parse_args().board
    folder=ROOT/'native-checks'/name;path=ROOT/'electronics'/name/(name+'.kicad_pcb')
    rows=json.loads((folder/'summary.json').read_text())
    if next(r for r in rows if r['check']=='drc')['input_sha256']!=hashlib.sha256(path.read_bytes()).hexdigest():
        raise RuntimeError('Native report is stale')
    data=json.loads((folder/'drc.json').read_text());text=path.read_text();count=0
    for violation in data['violations']:
        if violation['type']!='via_dangling':continue
        for item in violation['items']:
            ident=item['uuid'];marker=text.index(ident);start=text.rfind('(via',0,marker);chunk=balanced(text,start)
            if ident not in chunk:raise RuntimeError('Removal is not a via')
            text=text[:start]+text[start+len(chunk):];count+=1
    path.write_text(text);board=pcbnew.LoadBoard(str(path));pcbnew.ZONE_FILLER(board).Fill(board.Zones());pcbnew.SaveBoard(str(path),board)
    print('Native-identified dangling vias removed:',count)


if __name__=='__main__':main()
