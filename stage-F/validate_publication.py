"""Sequential, logged verification of the source snapshot being published."""
from pathlib import Path
import subprocess,sys,json,re,datetime
ROOT=Path(__file__).resolve().parent;PROJECT=ROOT.parent


def main():
    out=ROOT/'publication-checks';out.mkdir(exist_ok=True)
    py=sys.executable;kicad=PROJECT/'.tooling/kicad/bin/python.exe';cad=PROJECT/'.tooling/cad/Scripts/python.exe'
    runs=[('software',['C:/Program Files/Git/bin/bash.exe','<suite-lock.sh>',
             'guided-probe-publication-20261208',py,'-m','unittest','discover','-s','software','-v']),
          ('javascript-selection',['node','software/visual/test_selection.cjs']),
          ('javascript-syntax',['node','--check','software/visual/app.js']),
          ('javascript-guide',['node','software/visual/test_guide.cjs']),
          ('javascript-guide-syntax',['node','--check','software/visual/guide.js']),
          ('javascript-evidence',['node','software/visual/test_evidence.cjs']),
          ('javascript-evidence-syntax',['node','--check','software/visual/evidence.js']),
          ('javascript-camera-fixture-syntax',['node','--check','software/visual/browser_checks/evidence_setup.js']),
          ('javascript-camera-acceptance-syntax',['node','--check','software/visual/browser_checks/evidence_checks.js'])]
    for name,interpreter,pattern in (
        ('board-layouts',kicad,'test_board_layouts.py'),('adc-router',kicad,'test_adc_router.py'),
        ('isolation-layout',kicad,'test_isolation_layout.py'),('fault-latch',py,'test_fault_latch.py'),
        ('load-power-layout',kicad,'test_load_power_layout.py'),('native-net-sync',kicad,'test_native_net_sync.py'),
        ('load-limits',py,'test_load_limits.py'),('load-monitor',py,'test_load_monitor.py'),('review-evidence',py,'test_review_evidence.py'),
        ('panel-geometry',cad,'test_panel_geometry.py'),('browser-evidence',py,'test_browser_evidence.py')):
        runs.append((name,[str(interpreter),'-m','unittest','discover','-s','stage-F','-p',pattern,'-v']))
    results=[]
    for name,command in runs:
        run=subprocess.run(command,cwd=PROJECT,capture_output=True,text=True)
        output=run.stdout+run.stderr;(out/(name+'.log')).write_text(output,encoding='utf-8')
        count=re.search(r'Ran (\d+) tests?',output)
        row=dict(scope=name,exit_code=run.returncode,python_tests=int(count[1]) if count else 0,
                 shared_full_suite_lock=name=='software')
        cases=re.search(r'(\d+)/(\d+) evidence regressions passed',output)
        if cases:row['javascript_cases_passed']=int(cases[1]);row['javascript_cases_total']=int(cases[2])
        results.append(row);print(json.dumps(row),flush=True)
        if run.returncode:break
    result=dict(status='PASS_SOFTWARE_AND_SOURCE_CHECKS_ONLY' if len(results)==len(runs) and all(r['exit_code']==0 for r in results) else 'FAIL',
        verified_at_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
        python_tests=sum(r['python_tests'] for r in results),runs=results,
        hardware_qualified=False,fabrication_released=False,energized_operation_authorized=False)
    (out/'summary.json').write_text(json.dumps(result,indent=2))
    return int(result['status']=='FAIL')


if __name__=='__main__':raise SystemExit(main())
