"""Read-only pre-push checks of Git-selected files; never prints secret matches."""
from pathlib import Path
import subprocess,re,json
ROOT=Path(__file__).resolve().parents[1]


def main():
    paths=[p for p in subprocess.check_output(['git','ls-files','--cached','--others','--exclude-standard','-z'],cwd=ROOT).decode().split('\0') if p]
    blocked=[];sizes=[];secret_hits=[]
    patterns=[re.compile(rb'gh[pousr]_[A-Za-z0-9]{30,}'),re.compile(rb'github_pat_[A-Za-z0-9_]{40,}'),
              re.compile(rb'sk-proj-[A-Za-z0-9_-]{30,}'),re.compile(rb'-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----')]
    for relative in paths:
        path=ROOT/relative
        if path.is_symlink():blocked.append(relative+': symbolic link requires review');continue
        if not path.resolve().is_relative_to(ROOT.resolve()):blocked.append(relative+': outside source root');continue
        if any(p in ('.tooling','__pycache__','node_modules','backups','datasheets') for p in path.relative_to(ROOT).parts):blocked.append(relative+': excluded directory')
        size=path.stat().st_size;sizes.append((size,relative))
        if size>=100*1024*1024:blocked.append(relative+': exceeds GitHub file limit')
        if size<=10*1024*1024:
            data=path.read_bytes()
            if any(pattern.search(data) for pattern in patterns):secret_hits.append(relative)
    if secret_hits or blocked:raise RuntimeError(json.dumps(dict(blocked=blocked,secret_match_files=secret_hits)))
    if 'references/MartinD-MIT/LICENSE' not in paths:raise RuntimeError('Missing retained third-party license')
    print(json.dumps(dict(status='READY_FOR_PRIVATE_SOURCE_PUBLICATION',files=len(paths),
        total_bytes=sum(n for n,_ in sizes),largest_files=[dict(path=p,bytes=n) for n,p in sorted(sizes,reverse=True)[:8]],
        secret_pattern_matches=0,excluded_toolchains_and_archives=True),indent=2))


if __name__=='__main__':main()
