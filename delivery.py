"""Audit provenance and delivery timing. No task code is executed."""
from collections import Counter
from pathlib import Path
from statistics import median
from zipfile import ZipFile
import json
import subprocess
import sys
import yaml

entry = Path(sys.argv[1])
root = entry / 'artifacts'
def git(*args):
    return subprocess.check_output(['git','-C',str(entry),*args],text=True).strip()
assert git('rev-parse','HEAD') == '1d04b5c5b6c3aaee46f81683939be5dfc9a80082'
assert git('status','--porcelain') == ''
manifest=json.loads((root/'manifest.json').read_bytes())
dev=yaml.safe_load(Path(sys.argv[2]).read_text())
if isinstance(dev, dict):
    dev=dev['tasks']
archives={t['id'] for t in dev if any(f.endswith('/submission.zip') for f in t['deliverables'])}
assert len(archives)==12
assert len(manifest['tasks'])==29
first=[]
counts=Counter()
for task,record in manifest['tasks'].items():
    base=root/task
    for fn,sha in record['files'].items():
        path=(base/'files'/fn).relative_to(entry)
        assert git('rev-parse','HEAD:'+str(path))==sha
        counts['files']+=1
    if record.get('final_message'):
        assert git('rev-parse','HEAD:artifacts/'+task+'/final_message.md')==record['final_message']
        counts['messages']+=1
    trace=json.loads((base/'trajectory.json').read_bytes())
    labels = {'claude-opus-5-5','anthropic/claude-opus-5-5'}
    assert trace['agent']['model_name'] in labels
    counts['Opus 5.5 headers']+=1
    steps=trace['steps']
    actions=[s for s in steps if s['source']=='agent']
    models = Counter(a.get('model_name') or '<unlabeled>' for a in actions)
    assert actions and set(models).issubset(labels | {'<unlabeled>'})
    if models['<unlabeled>'] or len(models)!=1:
        print('Metadata detail',task,models)
    counts.update(models)
    if models['anthropic/claude-opus-5-5']:
        counts['traces with an Opus label']+=1
    counts['traces']+=1
    counts['agent steps']+=len(actions)
    if task not in archives:
        continue
    # Only explicit literal mentions in arguments. A mention can be a plan,
    # source code, check, or a write, and does not establish a save time.
    mentions=[s['step_id'] for s in actions if any('submission.zip' in
        json.dumps(t['arguments']) for t in s.get('tool_calls',[]))]
    zips=list((base/'files').rglob('submission.zip'))
    if zips:
        assert len(zips)==1
        with ZipFile(zips[0]) as z:
            assert z.testzip() is None and z.namelist()
        counts['archives']+=1
        if mentions: first.append(mentions[0])
    else:
        calls=[t for a in actions for t in a.get('tool_calls',[])]
        print(task, len(calls), 'calls', Counter(t['function_name'] for t in calls))
        print('Direct writes:', [(a['step_id'],Path(t['arguments']['path']).name)
            for a in actions for t in a.get('tool_calls',[]) if t['function_name']=='write'])
    print(task, 'first literal filename mention:', mentions[:1], 'last step:',
          steps[-1]['step_id'], 'ZIP present:', bool(zips))
print('Verified counts:',counts)
print('First literal mention in delivered ZIP tasks:',sorted(first),'median:',median(first))
print('No inference. Model identifiers come from the released traces.')
