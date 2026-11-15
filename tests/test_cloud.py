import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'patch'))
from catalogue_loader import load_group, table_patterns, extra_patterns
from runtime_name_monitor import build_patterns

class CloudValidation(unittest.TestCase):
    def test_no_game_dependency(self):
        # A nonexistent game path cannot be opened by repository-only pattern builds.
        self.assertEqual(build_patterns(),build_patterns(Path('/no-such-game')))
        for source,(target,_) in build_patterns().items():
            self.assertEqual(len(source),len(target))

    def test_reject_overflow(self):
        rows=[{'id':'bad','source_hex':'aabb','width':2,'english':'Long',
               'encoding':'decoded','context':'test','status':'translated'}]
        with patch('catalogue_loader.read_rows',return_value=rows):
            with self.assertRaises(ValueError): table_patterns()

    def test_reject_control_loss(self):
        rows=[{'id':'bad','source':'source','english':'Hello', 'baseline_english':'Hello/n',
               'status':'translated','template':['source',None,'test'],'translation_index':1}]
        with patch('catalogue_loader.read_rows',return_value=rows):
            with self.assertRaises(ValueError): load_group('menu')

    def test_candidate_cannot_activate(self):
        with patch('catalogue_loader.read_rows',return_value=[{'id':'bad','status':'candidate'}]):
            with self.assertRaises(ValueError): extra_patterns()

    def test_translation_edit_changes_bytes(self):
        row={'id':'test','source_hex':'aabbccdd','width':4,'english':'Yes',
             'encoding':'decoded','context':'test','status':'translated'}
        with patch('catalogue_loader.read_rows',return_value=[row]):
            self.assertEqual(table_patterns()[bytes.fromhex('aabbccdd')][0],b'Yes\0')

if __name__=='__main__': unittest.main()
