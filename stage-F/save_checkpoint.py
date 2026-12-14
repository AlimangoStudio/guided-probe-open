"""Create a source-only checkpoint with a manifest; do not release fabrication."""
from pathlib import Path
import hashlib
import json
import os
import shutil
import zipfile

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT.parent / 'Guided-Probe-Checkpoint-2026-12-07.zip'
entries = []
for base, dirs, names in os.walk(ROOT):
    dirs[:] = sorted(d for d in dirs if d not in {'.git', '.tooling', '__pycache__', 'node_modules', '.venv'})
    for name in sorted(names):
        path = Path(base) / name
        if path.suffix.lower() in {'.zip', '.pyc', '.bin', '.elf'} or name == 'CHECKPOINT-MANIFEST.json':
            continue
        entries.append((path, path.relative_to(ROOT).as_posix()))
manifest = {
    'snapshot': '2026-12-07', 'work_status': 'PAUSED_BY_OWNER',
    'stage_complete': False, 'fabrication_released': False,
    'repository_created': False,
    'files': [{'path': rel, 'sha256': hashlib.sha256(path.read_bytes()).hexdigest()}
              for path, rel in entries],
}
with zipfile.ZipFile(DEST, 'w', zipfile.ZIP_DEFLATED) as archive:
    for path, rel in entries:
        archive.write(path, 'Guided-Probe/' + rel)
    archive.writestr('Guided-Probe/CHECKPOINT-MANIFEST.json', json.dumps(manifest, indent=2) + '\n')
with zipfile.ZipFile(DEST) as archive:
    for entry in manifest['files']:
        data = archive.read('Guided-Probe/' + entry['path'])
        if hashlib.sha256(data).hexdigest() != entry['sha256']:
            raise RuntimeError('Snapshot verification failed: ' + entry['path'])
digest = hashlib.sha256(DEST.read_bytes()).hexdigest()
DEST.with_suffix('.zip.sha256').write_text(digest + '  ' + DEST.name + '\n', encoding='utf-8')
delivery = Path('<downloads>')
if not delivery.is_dir():
    raise RuntimeError('Expected delivery directory <downloads> is unavailable; local checkpoint saved')
backup = delivery / DEST.name
shutil.copy2(DEST, backup)
shutil.copy2(DEST.with_suffix('.zip.sha256'), delivery / (DEST.name + '.sha256'))
shutil.copy2(ROOT / 'CHECKPOINT.md', delivery / 'Guided-Probe-CHECKPOINT-2026-12-07.md')
if hashlib.sha256(backup.read_bytes()).hexdigest() != digest:
    raise RuntimeError('Delivery archive hash mismatch')
print(json.dumps({'status': 'VERIFIED', 'archive': str(DEST), 'file_count': len(entries),
                  'bytes': DEST.stat().st_size, 'sha256': digest, 'verified_backup': str(backup)}))
