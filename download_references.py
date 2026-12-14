"""Download exact, permissively licensed source references for offline inspection."""
from pathlib import Path
import hashlib
import json
import urllib.request
import xml.etree.ElementTree as ET

BASE=Path(__file__).resolve().parent/"references"/"MartinD-MIT"
REPO="MartinD-CZ/STM32F1-open-source-multimeter"
SHA="79df3bc0b744beb2b9bbe851fb5268cc55a7e554"
PATHS=["LICENSE","hardware/v15.sch","hardware/v15.brd",
       "hardware/V15_USB_isolator.sch","hardware/V15_USB_isolator.brd"]

def main():
    manifest=[]
    for rel in PATHS:
        url=f"https://raw.githubusercontent.com/{REPO}/{SHA}/{rel}"
        request=urllib.request.Request(url,headers={"User-Agent":"GuidedProbe-reference-downloader"})
        with urllib.request.urlopen(request,timeout=30) as r:
            data=r.read(3_000_001)
        if len(data)>3_000_000: raise ValueError("Unexpected reference size")
        if rel.endswith((".sch",".brd")):
            root=ET.fromstring(data)
            if root.tag!="eagle": raise ValueError("Expected EAGLE reference source")
        if rel=="LICENSE" and not data.startswith(b"MIT License"):
            raise ValueError("Unexpected licence")
        destination=BASE/rel
        destination.parent.mkdir(parents=True,exist_ok=True)
        destination.write_bytes(data)
        manifest.append({"path":rel,"url":url,"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()})
        print(rel,len(data),"bytes",flush=True)
    (BASE/"SOURCE.json").write_text(json.dumps(manifest,indent=2),encoding="utf-8")

if __name__=="__main__": main()
