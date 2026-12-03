# The curated V2 question bank is stored in questions.json.
import json
from pathlib import Path
q=json.loads(Path(__file__).with_name('questions.json').read_text())
assert len(q)==250 and len({x['text'] for x in q})==250
assert all(len(a.split())==1 for x in q for a in x['answers'])
print('250 unique questions validated')
