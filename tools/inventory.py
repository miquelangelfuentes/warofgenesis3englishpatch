"""Canonical candidate view: preserve raw data, replace proven bad battle boundaries."""
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]

def load_inventory():
    rows={}
    for path in sorted((ROOT/'reference/inventory').glob('*.json')):
        if path.name=='manifest.json': continue
        for row in json.loads(path.read_text(encoding='utf-8')):
            if row['id'] in rows: raise ValueError('Duplicate inventory ID')
            rows[row['id']]=row
    evidence=json.loads((ROOT/'reference/battle-structure/boundary_evidence.json').read_text(encoding='utf-8'))
    for key,item in evidence.items():
        if item['result']!='verified-text-boundary': rows.pop(key,None)
    records=json.loads((ROOT/'reference/battle-structure/records.json').read_text(encoding='utf-8'))
    for row in records:
        raw=row['source'].encode('cp949')
        if len(raw)!=row['text_bytes'] or hashlib.sha256(raw).hexdigest()!=row['source_sha256']:
            raise ValueError('Structured battle source changed: '+row['id'])
        if not any('\uac00'<=c<='\ud7a3' for c in row['source']): continue
        old=rows.get(row['id'])
        if old and old['source']!=row['source']: raise ValueError('Conflicting battle source')
        rows[row['id']]={**row,'byte_budget':row['text_bytes'],
                         'boundary_evidence':'structured-battle-record'}
    for key,row in rows.items():
        raw=row['source'].encode('cp949')
        if len(raw)!=row['byte_budget'] or hashlib.sha256(raw).hexdigest()!=row['source_sha256']:
            raise ValueError('Source hash or byte budget mismatch: '+key)
    return rows
