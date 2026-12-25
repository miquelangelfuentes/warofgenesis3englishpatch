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
from inventory import load_inventory
from audit_candidates import audit

# Review additions explicitly. Local files must never enter a checkpoint by extension.
PATCH_FILES = (
    "DDrawCompat/DDrawCompat.ini",
    "DDrawCompat/DDrawCompat_LICENSE.txt",
    "DDrawCompat/ddraw.dll",
    "Launch_Genesis3_English_CD_Music.cmd",
    "Launch_Genesis3_English_Names.cmd",
    "Launch_Genesis3_English_Names.ps1",
    "Launch_Genesis3_English_Windowed.cmd",
    "Launch_Genesis3_English_Windowed_CD_Music.cmd",
    "README.txt",
    "VERSION.txt",
    "attack_text.py",
    "catalogue/additional.json",
    "catalogue/database.json",
    "catalogue/decoded_dialogue.json",
    "catalogue/field.json",
    "catalogue/first_battle.json",
    "catalogue/maps.json",
    "catalogue/menu.json",
    "catalogue/menu_fragments.json",
    "catalogue/opening.json",
    "catalogue/tables.json",
    "catalogue/tutorial.json",
    "catalogue_loader.py",
    "config.example.json",
    "database_text.py",
    "field_story_dialogue.py",
    "first_battle_dialogue.csv",
    "map_text.py",
    "menu_text.py",
    "opening_story_dialogue.py",
    "runtime_name_monitor.py",
    "tutorial_dialogue.py",
)
CATALOGUES = tuple(name for name in PATCH_FILES if name.startswith("catalogue/"))


def checkpoint_files(root):
    files = []
    inputs = [(f"patch/{name}", name) for name in PATCH_FILES]
    inputs.extend([("README.md", "SETUP.md"), ("docs/CLOUD_WORKFLOW.md", "CLOUD_WORKFLOW.md")])
    for source, name in inputs:
        path = root
        for part in source.split("/"):
            path = path / part
            if path.is_symlink() or (hasattr(path, "is_junction") and path.is_junction()):
                raise ValueError(f"Linked checkpoint input: {name}")
        if not path.is_file():
            raise ValueError(f"Missing checkpoint input: {name}")
        files.append((path, name))
    return files


def build(output, revision):
    files = checkpoint_files(ROOT)
    patterns = build_patterns()  # Deliberately no game-directory argument.
    for source,(target,label) in patterns.items():
        if not source or len(source) != len(target):
            raise ValueError('Unsafe pattern: '+label)
    inventory = load_inventory()
    for row in read_rows('additional'):
        if row['id'] not in inventory or inventory[row['id']]['source'] != row['source']:
            raise ValueError('Additional text must match a committed inventory source')
    states=Counter()
    for name in CATALOGUES:
        path = ROOT / 'patch' / name
        for row in json.loads(path.read_text(encoding='utf-8')):
            states[row['status']]+=1
    report={'revision':revision,'pattern_count':len(patterns),
            'pattern_sha256':hashlib.sha256(json.dumps(sorted((k.hex(),v[0].hex()) for k,v in patterns.items())).encode()).hexdigest(),
            'catalogue_status_counts':dict(states),'discovery_candidates':len(inventory),
            'inventory_complete':False,'gameplay_tested':False,
            'notes':'Catalogue rows include encoded/decoded variants. Candidates overlap existing translations. Counts are not a completion percentage.'}
    output.mkdir(parents=True,exist_ok=True)
    candidate_audit = audit(output/'candidate-audit')
    report['candidate_audit'] = {
        key:candidate_audit[key] for key in
        ('raw_candidate_occurrences','unique_exact_sources','duplicate_occurrences','unique_source_mapping_coverage')}
    (output/'progress.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    summary=f"# Checkpoint {revision}\n\nValidated {len(patterns)} fixed-length memory patterns.\n\n"
    summary+=f"Discovery inventory: {len(inventory)} candidates (not an exhaustive list, and not all untranslated).\n\n"
    summary+="Gameplay not tested by CI. See docs/CLOUD_WORKFLOW.md for review instructions.\n"
    (output/'progress.md').write_text(summary,encoding='utf-8')
    files.append((output/'progress.json','CHECKPOINT.json'))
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
