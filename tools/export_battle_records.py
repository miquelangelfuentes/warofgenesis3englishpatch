"""One-time structural battle extraction; emits text and boundary metadata only."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import struct

ROOT=Path(__file__).resolve().parents[1]

def parse_dialogue(data):
    if data == b'\0\0': return 2, []  # Empty-count sentinel found in ten members.
    if len(data)<6: raise ValueError('short header')
    count,size,reserved=struct.unpack_from('<HHH',data)
    if count<1 or reserved!=0: raise ValueError('unsupported count/reserved')
    header=6+(count-1)*2
    if header+size!=len(data): raise ValueError('header/text length mismatch')
    ends=list(struct.unpack_from(f'<{count-1}H',data,6))+[size]
    starts=[0]+ends[:-1]
    if any(a>=b for a,b in zip(starts,ends)): raise ValueError('non-increasing record ends')
    rows=[]
    for number,(start,end) in enumerate(zip(starts,ends),1):
        field=data[header+start:header+end]
        term=field.find(b'\xff')
        if term<0: raise ValueError('unterminated record')
        if any(b!=255 for b in field[term:]): raise ValueError('non-padding after terminator')
        raw=bytes(255-b for b in field[:term])
        text=raw.decode('cp949')
        rows.append({'record':number,'offset':header+start,'field_bytes':end-start,
                     'text_bytes':term,'source':text,'source_sha256':hashlib.sha256(raw).hexdigest()})
    return header,rows

def export(game, output):
    directory=game/'Btls'
    idx=(directory/'Btls.idx').read_bytes();pak=(directory/'Btls.pak').read_bytes()
    count=struct.unpack_from('<I',idx)[0]
    if len(idx)<4+count*30: raise ValueError('short archive index')
    members={}; origins={}
    for i in range(count):
        at=4+i*30
        name=idx[at:at+22].split(b'\0')[0].decode('ascii')
        start,end=struct.unpack_from('<II',idx,at+22)
        if not 0<=start<=end<len(pak): raise ValueError('invalid archive bounds')
        if name.lower().endswith('.dlg'):
            members[name]=pak[start:end+1];origins[name]='archive'
    for path in directory.glob('*.dlg'):
        members[path.name]=path.read_bytes();origins[path.name]='loose-update'
    originals=json.loads((ROOT/'reference/inventory/Btls.json').read_text(encoding='utf-8'))
    by_member={}
    for r in originals: by_member.setdefault(r['id'].split(':')[0].split('/')[1],[]).append(r)
    records=[];evidence={};files=[];failures=[]
    for name,data in sorted(members.items()):
        try: header,parsed=parse_dialogue(data)
        except (ValueError,UnicodeDecodeError,struct.error) as error:
            failures.append({'member':name,'reason':str(error),'sha256':hashlib.sha256(data).hexdigest()})
            continue
        files.append({'member':name,'origin':origins[name],'sha256':hashlib.sha256(data).hexdigest(),
                      'header_bytes':header,'record_count':len(parsed)})
        for row in parsed:
            row['id']=f'Btls/{name}:{row["offset"]:08x}'
            row['member']='Btls/'+name
            row['status']='structurally-extracted-not-reviewed'
            row['english']=''
            records.append(row)
        for old in by_member.get(name,[]):
            offset=int(old['id'].rsplit(':',1)[1],16)
            end=offset+old['byte_budget']
            overlapping=[r for r in parsed if r['offset']<=end and r['offset']+r['field_bytes']>offset]
            exact=next((r for r in parsed if r['offset']==offset and r['source']==old['source']),None)
            state='verified-text-boundary' if exact else ('includes-header-bytes' if offset<header else 'boundary-mismatch')
            evidence[old['id']]={'result':state,'structured_records':[r['id'] for r in overlapping]}
    original_ids={r['id'] for r in originals}
    summary={'parsed_members':len(files),'failed_members':len(failures),'structured_records':len(records),
             'empty_members':sum(f['record_count']==0 for f in files),
             'raw_candidate_boundary_results':dict(Counter(r['result'] for r in evidence.values())),
             'records_without_same_raw_id':sum(r['id'] not in original_ids for r in records),
             'scope':'Effective installed .dlg members only; no claim about unused or alternative disc versions.'}
    output.mkdir(parents=True,exist_ok=True)
    for name,data in [('records',records),('boundary_evidence',evidence),('files',files),('failures',failures),('summary',summary)]:
        (output/(name+'.json')).write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(summary,indent=2))

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--game-directory',type=Path,required=True)
    parser.add_argument('--output',type=Path,default=ROOT/'reference/battle-structure')
    args=parser.parse_args();export(args.game_directory,args.output)
