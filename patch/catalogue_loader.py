"""Repository-owned translation data, usable without Windows or game files."""
import json
import re
from pathlib import Path

CATALOGUE = Path(__file__).with_name('catalogue')
TOKEN = re.compile(r'/[A-Za-z][0-9]*|%(?:\d+\$)?[ds]')

def read_rows(name):
    return json.loads((CATALOGUE / (name + '.json')).read_text(encoding='utf-8'))

def load_group(name):
    result = []
    seen = set()
    for entry in read_rows(name):
        if entry['id'] in seen:
            raise ValueError('Duplicate catalogue ID: ' + entry['id'])
        seen.add(entry['id'])
        english = entry['english']
        english.encode('ascii')
        if entry['status'] not in ('translated', 'reviewed', 'tested') or not english:
            raise ValueError('Active mapping must have English and a valid status: '+entry['id'])
        if TOKEN.findall(english) != TOKEN.findall(entry['baseline_english']):
            raise ValueError('Control tokens changed: '+entry['id'])
        row = list(entry['template'])
        row[entry['translation_index']] = english
        source_index = 2 if name == 'tutorial' else 0
        if row[source_index] != entry['source']:
            raise ValueError('Source/template mismatch: '+entry['id'])
        result.append(tuple(row))
    return result

def table_patterns():
    patterns = {}
    translations = {}
    seen = set()
    for entry in read_rows('tables'):
        if entry['id'] in seen or entry['status'] not in ('translated', 'reviewed', 'tested'):
            raise ValueError('Duplicate ID or invalid table status: '+entry['id'])
        seen.add(entry['id'])
        source = bytes.fromhex(entry['source_hex'])
        output = entry['english'].encode('ascii')
        width = entry['width']
        if width != len(source) or len(output) > width or not output:
            raise ValueError('Invalid table field: '+entry['id'])
        output += b'\0' * (width - len(output))
        if entry['encoding'] == 'inverted':
            output = bytes(255-b for b in output)
        elif entry['encoding'] != 'decoded':
            raise ValueError('Unknown table encoding')
        plain_source = bytes(255-b for b in source) if entry['encoding']=='inverted' else source
        key = (plain_source.rstrip(b'\0'), width)
        if key in translations and translations[key] != entry['english']:
            raise ValueError('Encoded/decoded name variants disagree: '+entry['id'])
        translations[key] = entry['english']
        if source in patterns and patterns[source][0] != output:
            raise ValueError('Conflicting table field: '+entry['id'])
        patterns[source] = (output, entry['context'])
    return patterns

def extra_patterns():
    """Explicitly promoted, reviewed inventory records. Candidates never auto-activate."""
    patterns = {}
    for entry in read_rows('additional'):
        if entry['status'] not in ('reviewed', 'tested'):
            raise ValueError('Additional records must be reviewed: '+entry['id'])
        source = entry['source'].encode('cp949') + b'\0'
        output = entry['english'].encode('ascii') + b'\0'
        if not entry['english'] or len(output) > len(source):
            raise ValueError('Additional translation exceeds budget: '+entry['id'])
        if TOKEN.findall(entry['source']) != TOKEN.findall(entry['english']):
            raise ValueError('Additional control tokens changed: '+entry['id'])
        if entry['mode'] != 'inverted-null':
            raise ValueError('Unsupported additional-record mode')
        output += b'\0' * (len(source)-len(output))
        source = bytes(255-b for b in source)
        output = bytes(255-b for b in output)
        if source in patterns and patterns[source][0] != output:
            raise ValueError('Conflicting additional record')
        patterns[source] = (output, entry['id'])
    return patterns
