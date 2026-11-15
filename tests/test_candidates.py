import struct
import sys
from pathlib import Path
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from export_battle_records import parse_dialogue
from audit_candidates import classify, coverage
from inventory import load_inventory

class CandidateAuditTests(unittest.TestCase):
    def test_structural_parser_does_not_decode_header(self):
        raw='예?'.encode('cp949')
        field=bytes(255-b for b in raw)+b'\xff'
        header,rows=parse_dialogue(struct.pack('<HHH',1,len(field),0)+field)
        self.assertEqual(header,6)
        self.assertEqual(rows[0]['source'],'예?')
        self.assertEqual(rows[0]['offset'],6)

    def test_reject_invalid_layout(self):
        with self.assertRaises(ValueError): parse_dialogue(struct.pack('<HHH',2,2,0)+b'\0\0')

    def test_empty_sentinel(self):
        self.assertEqual(parse_dialogue(b'\0\0'),(2,[]))

    def test_alternative_controls_not_rejected(self):
        kind,flags,_=classify('/m0[죠안]/t2/c5/n아버지...')
        self.assertEqual(kind,'dialogue-alternate-controls')
        self.assertEqual(flags,[])

    def test_partial_mapping_not_counted_complete(self):
        raw='살라딘 안녕하세요'.encode('cp949')
        key='살라딘'.encode('cp949')
        self.assertEqual(coverage(raw,{key:(b'A'*len(key),'name')})[0],'partial-pattern-match')

    def test_contaminated_candidate_cannot_be_promoted(self):
        inventory=load_inventory()
        self.assertNotIn('Btls/0006.dlg:00000018',inventory)
        self.assertEqual(inventory['Btls/0006.dlg:0000001e']['source'],'이 동굴이 정말 카디스로  통할까요?')
        self.assertEqual(inventory['Btls/0023.dlg:000000e2']['source'],'예?')

if __name__=='__main__': unittest.main()
