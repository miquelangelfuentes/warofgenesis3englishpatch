"""Build a reproducible test checkpoint using repository files only."""
import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'patch'))
from runtime_name_monitor import build_patterns
from catalogue_loader import read_rows

def build(output, revision):
    patterns = build_patterns()  # Deliberately no game-directory argument.
    for source,(target,label) in patterns.items():
        if not source or len(source) != len(target):
            raise ValueError('Unsafe pattern: '+label)
    inventory = {}
    for path in sorted((ROOT/'reference/inventory').glob('*.json')):
        if path.name == 'manifest.json': continue
        for row in json.loads(path.read_text(encoding='utf-8')):
            if row['id'] in inventory: raise ValueError('Duplicate inventory ID')
            if len(row['source'].encode('cp949')) != row['byte_budget']:
                raise ValueError('Inventory byte budget mismatch: '+row['id'])
            inventory[row['id']]=row
    for row in read_rows('additional'):
        if row['id'] not in inventory or inventory[row['id']]['source'] != row['source']:
            raise ValueError('Additional text must match a committed inventory source')
    states=Counter()
    for path in sorted((ROOT/'patch/catalogue').glob('*.json')):
        for row in json.loads(path.read_text(encoding='utf-8')):
            states[row['status']]+=1
    report={'revision':revision,'pattern_count':len(patterns),
            'pattern_sha256':hashlib.sha256(json.dumps(sorted((k.hex(),v[0].hex()) for k,v in patterns.items())).encode()).hexdigest(),
            'catalogue_status_counts':dict(states),'discovery_candidates':len(inventory),
            'inventory_complete':False,'gameplay_tested':False,
            'notes':'Catalogue rows include encoded/decoded variants. Candidates overlap existing translations. Counts are not a completion percentage.'}
    output.mkdir(parents=True,exist_ok=True)
    (output/'progress.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    summary=f"# Checkpoint {revision}\n\nValidated {len(patterns)} fixed-length memory patterns.\n\n"
    summary+=f"Discovery inventory: {len(inventory)} candidates (not an exhaustive list, and not all untranslated).\n\n"
    summary+="Gameplay not tested by CI. See docs/CLOUD_WORKFLOW.md for review instructions.\n"
    (output/'progress.md').write_text(summary,encoding='utf-8')
    files=[]
    # Explicit allowlist prevents local config, caches and game material entering builds.
    for p in sorted((ROOT/'patch').rglob('*')):
        rel=p.relative_to(ROOT/'patch')
        if not p.is_file() or '__pycache__' in rel.parts: continue
        if p.name == 'config.local.json': continue
        if p.suffix not in ('.py','.ps1','.cmd','.txt','.json','.ini','.dll','.csv'): continue
        files.append((p,rel.as_posix()))
    files.extend([(ROOT/'README.md','SETUP.md'),(ROOT/'docs/CLOUD_WORKFLOW.md','CLOUD_WORKFLOW.md'),
                  (output/'progress.json','CHECKPOINT.json')])
    with zipfile.ZipFile(output/'checkpoint.zip','w',compression=zipfile.ZIP_DEFLATED) as archive:
        for path,name in files:
            info=zipfile.ZipInfo(name,date_time=(2026,1,1,0,0,0))
            info.compress_type=zipfile.ZIP_DEFLATED
            archive.writestr(info,path.read_bytes())
    digest=hashlib.sha256((output/'checkpoint.zip').read_bytes()).hexdigest()
    (output/'SHA256SUMS.txt').write_text(digest+'  checkpoint.zip\n')
    print(json.dumps(report,indent=2))
    return report

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--output',type=Path,default=ROOT/'build/checkpoint')
    parser.add_argument('--revision',default=os.environ.get('GITHUB_SHA','local-uncommitted'))
    args=parser.parse_args()
    build(args.output,args.revision)
