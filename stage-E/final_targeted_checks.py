"""Check final display/step adjustments without taking a second full-suite slot."""
from pathlib import Path
import subprocess,sys,json
ROOT=Path(__file__).resolve().parent
rows=[]
for name,folder,pattern in [('dual-mode-final','software','test_dual_mode.py'),('qualification-final','software','test_qualification.py'),('hmi-final','stage-E','test_hmi_artifacts.py')]:
    result=subprocess.run([sys.executable,'-m','unittest','discover','-s',folder,'-p',pattern,'-v'],cwd=ROOT.parent,capture_output=True,text=True)
    (ROOT/'test-results'/(name+'.log')).write_text(result.stdout+result.stderr,encoding='utf-8')
    rows.append({'scope':pattern,'exit_code':result.returncode})
    print(name,result.returncode)
p=ROOT/'test-results/summary.json';data=json.loads(p.read_text())
data['final_targeted_rechecks']=rows
data['final_full_rerun']='Not run: shared suite lock held by another job; earlier locked 78-test run retained, followed by targeted final checks'
p.write_text(json.dumps(data,indent=2))
raise SystemExit(1 if any(r['exit_code'] for r in rows) else 0)
