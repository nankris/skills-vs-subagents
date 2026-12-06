import sys, json
sys.argv = sys.argv[:1] + ['--label', 'v2']
sys.path.insert(0, str(__import__('pathlib').Path(__file__).resolve().parents[1]))
from experiment import ROOT, ARMS, compound_tasks, execute, ModelClient, DEFAULT_BACKENDS
import os
jobs = os.environ['JOBS'].split(','); tag = os.environ['TAG']
OUT = ROOT/'results'/'v2'
client = ModelClient(**DEFAULT_BACKENDS['strong'], cache=OUT/f'cache-strong-{tag}.jsonl', timeout=600, retries=7)
S = {'temperature': 0.7, 'seed': 3}
T = {t['id']: t for t in compound_tasks(n=40)}
for j in jobs:
    jid = f'compound_{int(j):02d}'
    if any((OUT/'per-task'/f's3-{jid}-{a}.json').exists() for a in ARMS): continue  # job-level claim
    for a in ARMS:
        r = execute(T[jid], a, client, 'strong', S); r['run'] = 's3'
        (OUT/'per-task'/f's3-{jid}-{a}.json').write_text(json.dumps(r, ensure_ascii=False))
        print('s3', jid, a, r['parts_passed'], flush=True)
print('helper done', tag)
