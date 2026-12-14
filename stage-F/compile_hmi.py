"""Pinned ESP32 HMI compile only; no flashing or electrical authorization."""
from pathlib import Path
import subprocess,json,hashlib,shutil
ROOT=Path(__file__).resolve().parents[1];TOOL=ROOT/'.tooling/arduino'

def main():
    out=ROOT/'stage-F/firmware-build';out.mkdir(parents=True,exist_ok=True)
    alias=Path('<build-cache>')
    cfg=alias/'arduino-compile.yaml'
    cfg.write_text((TOOL/'arduino-cli.yaml').read_text().replace(TOOL.as_posix(),alias.as_posix()))
    cmd=[str(alias/'arduino-cli.exe'),'--config-file',str(cfg)]
    libraries=json.loads(subprocess.check_output(cmd+['lib','list','--json'],encoding='utf-8'))
    (out/'toolchain.json').write_text(json.dumps({'CLI':'1.6.0','core':'esp32:esp32@2.0.17','libraries':libraries,'flash_performed':False},indent=2))
    source=ROOT/'firmware/hmi_console/hmi_console.ino'
    builds=[]
    for count in (2,4):
        build=alias/('hmi-build-f-'+str(count))
        result=subprocess.run(cmd+['compile','--fqbn','esp32:esp32:esp32','--jobs','1','--build-property','compiler.cpp.extra_flags=-DHMI_ENCODER_COUNT='+str(count),'--build-path',str(build),str(source.parent)],capture_output=True,encoding='utf-8',errors='replace')
        (out/('compile-'+str(count)+'-knobs.log')).write_text(result.stdout+result.stderr,encoding='utf-8')
        item={'encoder_count':count,'exit_code':result.returncode,'artifacts':[]}
        if result.returncode==0:
            for f in build.glob('hmi_console.ino.*'):
                if f.suffix in ('.bin','.elf'):
                    item['artifacts'].append({'local_build_path':str(f),'sha256':hashlib.sha256(f.read_bytes()).hexdigest(),'included_in_archive':False})
        builds.append(item);print('Encoder profile',count,'exit',result.returncode,flush=True)
        if result.returncode:print((result.stdout+result.stderr)[-2200:]);break
    passed=len(builds)==2 and all(b['exit_code']==0 for b in builds)
    manifest={'status':'COMPILED' if passed else 'FAILED','builds':builds,
              'source_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),'firmware_flashing_authorized':False,
              'physical_communication_tested':False,'energy_functions_implemented':False}
    (out/'manifest.json').write_text(json.dumps(manifest,indent=2))
    print(json.dumps(manifest,indent=2));return 0 if passed else 1

if __name__=='__main__':raise SystemExit(main())
