"""Pin public GitHub metadata and locate source schematics; no code incorporation."""
import hashlib
import json
from pathlib import Path
import urllib.request
import urllib.parse

ROOT = Path(__file__).resolve().parent
REPOS = ["bve/OpenOSC", "fletto2/zoyi_gui",
         "MartinD-CZ/STM32F1-open-source-multimeter", "jduffy105/HydraMeter_0.4",
         "espotek-org/Labrador", "andrey-nakin/scpi-multimeter",
         "arachnidlabs/reload-pro", "eez-open/psu-hw",
         "latchdevel/C_ESR_METER", "dfreitas-git/Milliohmmeter"]


def get(url, limit=12_000_000):
    request = urllib.request.Request(url, headers={"User-Agent": "GuidedProbe-source-audit"})
    with urllib.request.urlopen(request, timeout=20) as response:
        raw = response.read(limit+1)
    if len(raw) > limit: raise ValueError("Source response exceeds limit")
    return raw


def run():
    records = []
    for repo in REPOS:
        try:
            commit = json.loads(get(f"https://api.github.com/repos/{repo}/commits/HEAD"))
            sha = commit["sha"]
            tree = json.loads(get(f'https://api.github.com/repos/{repo}/git/trees/{commit["commit"]["tree"]["sha"]}?recursive=1'))
            paths = [x["path"] for x in tree["tree"] if x["type"] == "blob"]
            diagrams = [p for p in paths if p.lower().endswith((".sch", ".kicad_sch", ".brd", ".kicad_pcb", ".pdf"))]
            licences = [p for p in paths if any(s in p.lower().split("/")[-1] for s in ("license", "licence", "copying"))]
            notices = []
            for p in [p for p in paths if "/" not in p and (p.lower().startswith("readme") or p in licences)][:4]:
                raw = get(f"https://raw.githubusercontent.com/{repo}/{sha}/{urllib.parse.quote(p)}",limit=1_000_000)
                text = raw.decode("utf-8",errors="replace")
                notices.append({"path":p,"sha256":hashlib.sha256(raw).hexdigest(),
                                "licence_related_lines":[line for line in text.splitlines()
                                  if any(k in line.lower() for k in ("licen", "gpl", "bsd", "cc by", "cern", "tapr"))][:12]})
            records.append({"repository":repo,"status":"VERIFIED_METADATA_ONLY",
                            "commit":sha,"date":commit["commit"]["committer"]["date"],
                            "tree_truncated":tree.get("truncated",False),
                            "schematic_board_pdf_paths":diagrams,"licence_paths":licences,
                            "notices":notices})
            print(repo,sha[:12],len(diagrams),"hardware/document files",flush=True)
        except Exception as exc:
            records.append({"repository":repo,"status":"BLOCKED","error":str(exc)})
            print(repo,"BLOCKED",str(exc),flush=True)
        (ROOT/"upstream-refresh-attempt.json").write_text(json.dumps(records,indent=2),encoding="utf-8")
    if any(r["status"] == "BLOCKED" for r in records):
        print("Refresh incomplete; preserved existing pinned audit/index.",flush=True)
        return
    (ROOT/"upstream-audit.json").write_text(json.dumps(records,indent=2),encoding="utf-8")
    lines=["# Pinned source and schematic index", "", "VERIFIED means metadata retrieved, not circuit validated.", ""]
    for r in records:
        lines += [f'## {r["repository"]}',"",f'Status: {r["status"]}',""]
        if "commit" not in r:
            lines += [r["error"],""]; continue
        repo,sha=r["repository"],r["commit"]
        lines += [f'Pinned revision: [{sha}](https://github.com/{repo}/tree/{sha})',""]
        for p in r["schematic_board_pdf_paths"][:18]:
            lines.append(f'- [{p}](https://github.com/{repo}/blob/{sha}/{urllib.parse.quote(p)})')
        lines += ["", "File-specific licences and dependencies must be reviewed before incorporation.", ""]
    (ROOT/"SOURCE-MANIFEST.md").write_text("\n".join(lines),encoding="utf-8")


if __name__ == "__main__": run()
