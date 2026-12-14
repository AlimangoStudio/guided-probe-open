"""Sequential verification with owner's full-suite lock; writes actual logs."""
from pathlib import Path
import subprocess,sys,json,re
ROOT=Path(__file__).resolve().parent;PROJECT=ROOT.parent

def main():
    out=ROOT/'test-results';out.mkdir(exist_ok=True);results=[]
    py=Path(sys.executable).as_posix()
    runs=[('software', ['C:/Program Files/Git/bin/bash.exe','<suite-lock.sh>','guided-probe-dual-mode',py,'-m','unittest','discover','-s','software','-v']),
          ('stage-C',[py,'-m','unittest','discover','-s','stage-C','-p','test_design.py','-v']),
          ('stage-D',[py,'-m','unittest','discover','-s','stage-D','-p','test_stage_d_artifacts.py','-v']),
          ('stage-E',[py,'-m','unittest','discover','-s','stage-E','-p','test_hmi_artifacts.py','-v'])]
    for name,command in runs:
        result=subprocess.run(command,cwd=PROJECT,text=True,capture_output=True)
        text=result.stdout+result.stderr;(out/(name+'.log')).write_text(text,encoding='utf-8')
        count=re.search(r'Ran (\d+) tests?',text)
        row={'scope':name,'exit_code':result.returncode,'tests':int(count[1]) if count else None,'shared_lock':name=='software'}
        results.append(row);print(json.dumps(row),flush=True)
        if result.returncode:break
    data={'status':'VERIFIED_SOFTWARE_SOURCE_AND_ARTIFACT_TESTS_ONLY' if all(r['exit_code']==0 for r in results) and len(results)==4 else 'FAIL',
          'tests':sum(r['tests'] or 0 for r in results),'runs':results,'physical_HMI_qualified':False,'firmware_compiled':False,'energized_release':False}
    (out/'summary.json').write_text(json.dumps(data,indent=2));return 0 if data['status']!='FAIL' else 1

if __name__=='__main__':raise SystemExit(main())
