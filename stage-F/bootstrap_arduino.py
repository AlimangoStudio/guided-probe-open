"""Project-local official Arduino tooling; never flashes a board."""
from pathlib import Path
import urllib.request,json,zipfile,hashlib,subprocess
ROOT=Path(__file__).resolve().parents[1];TOOL=ROOT/'.tooling/arduino';TOOL.mkdir(exist_ok=True)

def fetch(url):
    request=urllib.request.Request(url,headers={'User-Agent':'GuidedProbe-engineering'})
    return urllib.request.urlopen(request,timeout=60).read()
def main():
    release=json.loads(fetch('https://api.github.com/repos/arduino/arduino-cli/releases/tags/v1.6.0'))
    asset=next(x for x in release['assets'] if x['name'].endswith('Windows_64bit.zip'))
    content=fetch(asset['browser_download_url']);digest=hashlib.sha256(content).hexdigest()
    expected=asset.get('digest')
    if expected and expected.startswith('sha256:'):assert digest==expected[7:]
    archive=TOOL/asset['name'];archive.write_bytes(content)
    with zipfile.ZipFile(archive) as z:
        for name in z.namelist():
            if name.endswith('arduino-cli.exe'):(TOOL/'arduino-cli.exe').write_bytes(z.read(name))
    (TOOL/'download-evidence.json').write_text(json.dumps({'source':asset['browser_download_url'],'sha256':digest,'release_digest':expected},indent=2))
    config=TOOL/'arduino-cli.yaml'
    config.write_text('board_manager:\n  additional_urls:\n    - https://espressif.github.io/arduino-esp32/package_esp32_index.json\ndirectories:\n  data: '+(TOOL/'data').as_posix()+'\n  downloads: '+(TOOL/'downloads').as_posix()+'\n  user: '+(TOOL/'user').as_posix()+'\n')
    command=[str(TOOL/'arduino-cli.exe'),'--config-file',str(config)]
    out=ROOT/'stage-F/firmware-build';out.mkdir(parents=True,exist_ok=True)
    for name,args in [('index',['core','update-index']),('core',['core','install','esp32:esp32@2.0.17']),
                      ('libraries',['lib','install','Adafruit SSD1306','ArduinoJson@7.4.2'])]:
        result=subprocess.run(command+args,capture_output=True,text=True)
        (out/('bootstrap-'+name+'.log')).write_text(result.stdout+result.stderr,encoding='utf-8')
        print(name,result.returncode,flush=True)
        if result.returncode:raise SystemExit(result.returncode)
    (out/'toolchain.json').write_text(json.dumps({'CLI':'1.6.0','core':'esp32:esp32@2.0.17','download_sha256':digest,
      'libraries':json.loads(subprocess.check_output(command+['lib','list','--json'],text=True)),'flash_performed':False},indent=2))

if __name__=='__main__':main()
