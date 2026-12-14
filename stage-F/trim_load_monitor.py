"""Remove only native-reported dangling monitor copper and refresh evidence."""
from pathlib import Path
from datetime import datetime,timezone
import sys,json,hashlib,shutil,subprocess,argparse
import pcbnew
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'stage-D'))
from native_libraries import balanced


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--board',choices=('load_monitor','load_cc'),default='load_monitor');name=parser.parse_args().board
    path=ROOT/'electronics'/name/(name+'.kicad_pcb');out=ROOT/'native-checks'/name
    shutil.copy2(path,ROOT/'backups'/('monitor-trim-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')+'.kicad_pcb'))
    for attempt in range(8):
        rows=json.loads((out/'summary.json').read_text())
        if next(r for r in rows if r['check']=='drc')['input_sha256']!=hashlib.sha256(path.read_bytes()).hexdigest():
            raise ValueError('Refresh native DRC before trimming copper')
        data=json.loads((out/'drc.json').read_text());text=path.read_text();removed=0
        for violation in data['violations']:
            if violation['type'] not in ('track_dangling','via_dangling'):continue
            for item in violation['items']:
                ident=item['uuid']
                if ident not in text:continue
                marker=text.index(ident);kind='(via' if violation['type']=='via_dangling' else '(segment'
                start=text.rfind(kind,0,marker);chunk=balanced(text,start)
                if ident not in chunk:raise ValueError('Dangling copper removal scope mismatch')
                text=text[:start]+text[start+len(chunk):];removed+=1
        if not removed:return
        path.write_text(text);board=pcbnew.LoadBoard(str(path))
        pcbnew.ZONE_FILLER(board).Fill(board.Zones());pcbnew.SaveBoard(str(path),board)
        run=subprocess.run([sys.executable,str(ROOT/'check_hmi.py'),'--board',name],capture_output=True,text=True)
        if run.returncode not in (0,1):raise RuntimeError(run.stderr)
        print('Native dangling copper removed:',removed,flush=True)
    raise RuntimeError('Review remaining dangling copper manually')


if __name__=='__main__':main()
