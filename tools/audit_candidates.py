"""Audit every committed candidate against its bytes and current runtime mappings.

Pure repository operation. Classifications are triage evidence, never approval.
"""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'patch'))
from runtime_name_monitor import build_patterns
from inventory import load_inventory

TOKENS = re.compile(r'/[A-Za-z][0-9]*')

def classify(source):
    flags = []
    tokens = TOKENS.findall(source)
    body = TOKENS.sub('', source)
    hangul = sum('\uac00' <= c <= '\ud7a3' for c in body)
    if len(source.encode('cp949')) > 2048:
        flags.append('unusually-long-record')
    if source.count('[') != source.count(']'):
        flags.append('unbalanced-brackets')
    alternate = '/m0' in tokens and '/m1' not in tokens and '/n' in tokens and any(t.startswith('/t') for t in tokens)
    if '/m0' in tokens and '/m1' not in tokens and not alternate:
        flags.append('speaker-without-body-separator')
    if any(ord(c)<32 and c not in '\r\n\t' for c in source):
        flags.append('nonprinting-byte')
    if alternate:
        kind='dialogue-alternate-controls'
    elif '/m0' in tokens and '/m1' in tokens:
        kind='dialogue-record'
    elif tokens:
        kind='formatted-text'
    elif len(body) <= 30 and not re.search(r'[.!?。]', body):
        kind='label-or-short-text'
    else:
        kind='prose-candidate'
    # Do not reject Hanja, symbols, names, or punctuation as binary automatically.
    if not hangul:
        flags.append('no-hangul')
    return kind, flags, tokens

def coverage(raw, patterns):
    forms=[('decoded', raw, b'\0'), ('inverted', bytes(255-b for b in raw), b'\xff')]
    exact=[]
    for encoding, data, terminal in forms:
        for key in (data, data+terminal):
            if key in patterns:
                target,label=patterns[key]
                exact.append({'encoding':encoding,'label':label,'source_bytes':len(key),
                              'target_hex':target.hex()})
    if exact:
        return 'full-pattern-match',exact
    hits=[]
    for encoding,data,terminal in forms:
        haystack=data+terminal
        for key,(_,label) in patterns.items():
            if len(key)<4 or len(key)>len(haystack): continue
            offset=haystack.find(key)
            if offset>=0:
                hits.append({'encoding':encoding,'label':label,'offset':offset,'source_bytes':len(key)})
    return ('partial-pattern-match' if hits else 'no-pattern-match'),hits

def audit(output):
    patterns=build_patterns()
    manifest=json.loads((ROOT/'reference/inventory/manifest.json').read_text(encoding='utf-8'))
    members={r['path'] for r in manifest['files']}
    rows=[]
    seen=set()
    file_hashes={}
    for path in sorted((ROOT/'reference/inventory').glob('*.json')):
        file_hashes[path.name]=hashlib.sha256(path.read_bytes()).hexdigest()
        if path.name=='manifest.json': continue
        for row in json.loads(path.read_text(encoding='utf-8')):
            key=row['id']
            if key in seen: raise ValueError('Duplicate ID: '+key)
            seen.add(key)
            member,offset=key.rsplit(':',1)
            if member not in members: raise ValueError('Unknown member: '+key)
            int(offset,16)
            raw=row['source'].encode('cp949')
            if len(raw)!=row['byte_budget']: raise ValueError('Byte budget mismatch: '+key)
            if hashlib.sha256(raw).hexdigest()!=row['source_sha256']:
                raise ValueError('Source digest mismatch: '+key)
            if TOKENS.findall(row['source'])!=row['control_tokens']:
                raise ValueError('Control-token mismatch: '+key)
            rows.append(row)
    if len(rows)!=manifest['candidates']: raise ValueError('Manifest count mismatch')
    raw_count=len(rows)
    raw_unique=len({r['source'] for r in rows})
    rows=list(load_inventory().values())
    structure=json.loads((ROOT/'reference/battle-structure/summary.json').read_text(encoding='utf-8'))
    groups=defaultdict(list)
    for row in rows: groups[row['source']].append(row)
    findings=[]
    member_counts=defaultdict(Counter)
    categories=Counter(); statuses=Counter(); flags_count=Counter()
    for source, occurrences in sorted(groups.items(),key=lambda pair:pair[1][0]['id']):
        kind,flags,tokens=classify(source)
        state,matches=coverage(source.encode('cp949'),patterns)
        group_id='text-'+hashlib.sha256(source.encode('utf-8')).hexdigest()[:20]
        priority = 'boundary-review' if flags else ('translation' if state!='full-pattern-match' else 'playtest-existing')
        findings.append({'id':group_id,'source':source,'occurrences':[r['id'] for r in occurrences],
                         'kind':kind,'flags':flags,'coverage':state,'mapping_evidence':matches,
                         'next_action':priority,'byte_budget':occurrences[0]['byte_budget'],
                         'control_tokens':tokens,'review_status':'unreviewed'})
        categories[kind]+=1;statuses[state]+=1
        flags_count.update(flags)
        for row in occurrences:
            member=row['id'].rsplit(':',1)[0]
            member_counts[member]['candidates']+=1
            member_counts[member][state]+=1
            if flags:member_counts[member]['flagged']+=1
    # Preserve source order and immediate context without repeating the entire script.
    by_member=defaultdict(list)
    for row in rows: by_member[row['id'].rsplit(':',1)[0]].append(row)
    contexts={}
    for member, local in by_member.items():
        local.sort(key=lambda row:int(row['id'].rsplit(':',1)[1],16))
        for i,row in enumerate(local):
            contexts[row['id']]={'previous':local[i-1]['id'] if i else None,
                                 'next':local[i+1]['id'] if i+1<len(local) else None}
    summary={'raw_candidate_occurrences':raw_count,'raw_unique_sources':raw_unique,
             'candidate_occurrences':len(rows),'unique_exact_sources':len(groups),
             'duplicate_occurrences':len(rows)-len(groups),'duplicate_groups':sum(len(g)>1 for g in groups.values()),
             'members_with_candidates':len(by_member),'scanned_members':len(members),
             'unique_source_categories':dict(categories),'unique_source_mapping_coverage':dict(statuses),
             'flag_counts':dict(flags_count),'raw_inventory_sha256':file_hashes,
             'battle_structure':structure,
             'full_game_coverage_proven':False,'human_review_complete':False,
             'coverage_definition':'Exact byte-pattern availability, not runtime execution or linguistic quality.'}
    output.mkdir(parents=True,exist_ok=True)
    for name,data in [('summary',summary),('unique_sources',findings),('contexts',contexts),
                      ('members',{k:dict(v) for k,v in sorted(member_counts.items())})]:
        (output/(name+'.json')).write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    report='# Candidate audit\n\n'
    report+=f"Validated all **{raw_count:,} raw occurrences** ({raw_unique:,} exact source strings), then applied structural battle corrections. The corrected view contains **{len(rows):,} occurrences** representing **{len(groups):,} exact source strings**. "
    report+=f"There are {len(rows)-len(groups):,} repeated occurrences across {len(by_member):,} members with candidates.\n\n"
    report+='## Existing mapping evidence\n\n'
    for state,count in sorted(statuses.items()): report+=f'- {state}: {count:,} unique strings\n'
    report+='\nA full match means matching source bytes exist in the patch. A partial match may translate only a name or fragment. Neither proves the line displays correctly or is linguistically reviewed.\n\n'
    report+='## Triage\n\n'
    for kind,count in sorted(categories.items()): report+=f'- {kind}: {count:,}\n'
    report+='\n## Boundaries and missing coverage\n\n'
    report+='- All 443 installed battle-dialogue members were parsed: 433 populated and 10 empty. There are 3,367 structured records, including non-Korean and empty entries.\n'
    report+='- 28 raw battle candidates include header bytes. They are excluded from promotion; corrected records use their real offsets. The structural export also recovers short text and records the original detector missed.\n'
    report+='- A separate one-Hangul-syllable pass found 30 occurrences. Ten battle occurrences are already covered by structured extraction. The 20 field/chapter occurrences remain a separate boundary-review queue in `reference/short-text`; they are not automatically activated.\n'
    report+='- The original detector required at least four bytes and two Hangul syllables: shorter names, one-syllable labels and punctuation-only entries can be missing.\n'
    report+='- Only inverted CP949 runs ending in a null byte were captured. Plain CP949, fixed-width fields, other terminators and malformed boundaries are not comprehensively covered.\n'
    report+='- This discovery scan covers Flds, Btls and Chps. Dats, Chars and Eps have older extracts/mappings elsewhere in the repository but have not been exhaustively reconciled here. Executable text, text in images and disc-specific alternatives also remain coverage gaps.\n'
    report+='- Loose update files were selected over archive members by filename. Runtime precedence and alternative disc versions have not been verified for every member.\n'
    report+='- No source has been rejected solely because it contains Hanja, symbols or unusual punctuation. Flagged entries remain visible for boundary review.\n'
    report+='- Exact duplicates share a work item but retain every location. Repeated Korean can require different English by scene; global memory matching cannot distinguish those contexts.\n\n'
    report+='## Files\n\n`unique_sources.json` is the deduplicated work queue; `contexts.json` links neighbouring candidate IDs within each member; `members.json` provides per-member coverage. Raw inventory stays unchanged. Regenerate with `python tools/audit_candidates.py`. This is an exhaustive mechanical audit of the committed inventory, not a claim that every sentence was manually reviewed.\n'
    (output/'README.md').write_text(report,encoding='utf-8')
    print(json.dumps(summary,indent=2))
    return summary

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--output',type=Path,default=ROOT/'reference/candidate-audit')
    audit(parser.parse_args().output)
