"""Read-only validation; never attaches to or launches the game."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

parser = argparse.ArgumentParser()
parser.add_argument('--game-directory', type=Path)
args = parser.parse_args()
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'patch'))
from runtime_name_monitor import build_patterns, build_attack_table_patterns
from database_text import DATABASE_TEXT_MAP
from field_story_dialogue import FIELD_STORY_RECORD_MAP
from map_text import MAP_TEXT_MAP
from menu_text import MENU_TEXT_MAP
from opening_story_dialogue import OPENING_STORY_MAP
from tutorial_dialogue import TUTORIAL_DIALOGUE_MAP

patterns = build_patterns(args.game_directory)
for original, (replacement, label) in patterns.items():
    if not original or len(original) != len(replacement):
        raise ValueError(f'Unsafe replacement length: {label}')
result = {
    'opening_story_records': len(OPENING_STORY_MAP),
    'field_story_records': len(FIELD_STORY_RECORD_MAP),
    'tutorial_records': len(TUTORIAL_DIALOGUE_MAP),
    'interface_mappings': len(MENU_TEXT_MAP),
    'database_mappings': len(DATABASE_TEXT_MAP),
    'map_mappings': len(MAP_TEXT_MAP),
    'validated_fixed_length_patterns': len(patterns),
    'gameplay_tested_in_this_audit': False,
}
if args.game_directory:
    digest = hashlib.sha256((args.game_directory/'alpha.dll').read_bytes()).hexdigest().upper()
    if digest != 'B7201EF409552F144E8362D90808FE5C061ABAA4A4BBE439BF9ED72A4A28D4A8':
        raise ValueError('Unsupported alpha.dll; official Part 1 v1.04a required')
    result['installed_alpha_matches_104a'] = True
    result['attack_table_patterns'] = len(build_attack_table_patterns(args.game_directory))
print(json.dumps(result, indent=2))
