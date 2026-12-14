"""Package only the explicitly authorized unpowered fit-print files."""
from pathlib import Path
import zipfile,json,hashlib
ROOT=Path(__file__).resolve().parent

def main():
    manifest=json.loads((ROOT/'unpowered-fit/RELEASE.json').read_text())
    assert manifest['owner_authorized'] and not manifest['energized_operation_authorized']
    archive=ROOT.parent/'Guided-Probe-Unpowered-Fit-Stage-D.zip'
    with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED) as z:
        for path in sorted((ROOT/'unpowered-fit').iterdir()):
            if path.is_file():z.write(path,'UNPOWERED-FIT-ONLY/'+path.name)
    with zipfile.ZipFile(archive) as z:assert z.testzip() is None
    print(archive.name,archive.stat().st_size,hashlib.sha256(archive.read_bytes()).hexdigest())

if __name__=='__main__':main()
