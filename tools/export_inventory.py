"""One-time source discovery. Routine builds never call this or read the game."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import struct

def export(game, output, short_only=False):
    output.mkdir(parents=True, exist_ok=True)
    summary = {'method':'strict CP949, inverted null-delimited text candidates',
               'complete_inventory':False, 'excluded':'graphics, audio, executable text, unknown encodings',
               'files':[], 'candidates':0, 'short_only':short_only}
    for folder in ('Flds', 'Btls', 'Chps'):
        directory = game/folder
        members = {}
        idx, pak = directory/(folder+'.idx'), directory/(folder+'.pak')
        if idx.exists() and pak.exists():
            index, data = idx.read_bytes(), pak.read_bytes()
            count = struct.unpack_from('<I', index)[0]
            if len(index) < 4+count*30:
                raise ValueError('Truncated archive index')
            for i in range(count):
                at=4+i*30
                name=index[at:at+22].split(b'\0')[0].decode('ascii')
                start,end=struct.unpack_from('<II',index,at+22)
                if not (0 <= start <= end < len(data)):
                    raise ValueError('Archive member outside bounds')
                members[name]=data[start:end+1]
        # Installed update files supersede base archive members.
        for p in sorted(directory.iterdir()):
            if p.suffix.lower() in ('.flg','.fld','.dlg','.btl','.chp'):
                members[p.name]=p.read_bytes()
        rows=[]
        for name,data in sorted(members.items()):
            summary['files'].append({'path':folder+'/'+name,'sha256':hashlib.sha256(data).hexdigest()})
            plain=bytes(255-b for b in data)
            for match in re.finditer(rb'[^\x00\xff]{2,}\x00' if short_only else rb'[^\x00\xff]{4,}\x00', plain):
                raw=match.group()[:-1]
                try: source=raw.decode('cp949')
                except UnicodeDecodeError: continue
                hangul=sum('\uac00' <= c <= '\ud7a3' for c in source)
                if short_only:
                    if hangul!=1: continue
                elif hangul<2: continue
                if any(ord(c)<32 and c not in '\r\n\t' for c in source): continue
                key=f'{folder}/{name}:{match.start():08x}'
                rows.append({'id':key,'source':source,'english':'','status':'candidate',
                             'byte_budget':len(raw),'source_sha256':hashlib.sha256(raw).hexdigest(),
                             'control_tokens':re.findall(r'/[A-Za-z][0-9]*',source),
                             'notes':'Confirm text boundary, context and runtime path before promotion.'})
        (output/(folder+'.json')).write_text(json.dumps(rows,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        summary['candidates']+=len(rows)
    (output/'manifest.json').write_text(json.dumps(summary,indent=2)+'\n')
    print(json.dumps({'candidates':summary['candidates'],'members':len(summary['files'])}))

if __name__ == '__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--game-directory',type=Path,required=True)
    parser.add_argument('--output',type=Path,default=Path('reference/inventory'))
    parser.add_argument('--short-only',action='store_true',help='Separate discovery queue for one-syllable text; do not overwrite raw inventory')
    args=parser.parse_args()
    if args.short_only and args.output.resolve()==Path('reference/inventory').resolve():
        parser.error('Use a separate --output directory for short-only discovery')
    export(args.game_directory,args.output,args.short_only)
