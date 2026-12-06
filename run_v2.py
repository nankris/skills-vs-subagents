"""v2: 40 compound jobs, strong model only; runs = ref (temp 0, reuses v1 cache) + s1..s3 (temp 0.7, seed=run).
Shard jobs over parallel worker processes (each with its own cache) to use the server's 3 slots.
Usage: python3 run_v2.py --worker K --workers 3 [--runs ref s1 s2 s3] [--limit N]"""
import argparse, json
from experiment import ROOT, ARMS, compound_tasks, execute, ModelClient, DEFAULT_BACKENDS
p = argparse.ArgumentParser()
p.add_argument('--worker', type=int, default=0); p.add_argument('--workers', type=int, default=1)
p.add_argument('--runs', nargs='+', default=['ref', 's1', 's2', 's3']); p.add_argument('--limit', type=int, default=40)
p.add_argument('--label', default='v2')
a = p.parse_args()
OUT = ROOT / 'results' / a.label; (OUT / 'per-task').mkdir(parents=True, exist_ok=True)
client = ModelClient(**DEFAULT_BACKENDS['strong'], cache=OUT / f'cache-strong-w{a.worker}.jsonl', timeout=600, retries=7)
old = ROOT / 'results' / 'cache-strong.jsonl'  # v1 temp-0 calls: reused read-only for the ref run
if old.exists():
    for line in old.read_text().splitlines():
        try: item = json.loads(line); client.entries.setdefault(item['key'], item)
        except (ValueError, KeyError): pass
SAMPLING = {'ref': None, 's1': {'temperature': 0.7, 'seed': 1}, 's2': {'temperature': 0.7, 'seed': 2}, 's3': {'temperature': 0.7, 'seed': 3}}
tasks = [t for i, t in enumerate(compound_tasks(n=40)[:a.limit]) if i % a.workers == a.worker]
for run in a.runs:
    for t in tasks:
        for arm in ARMS:  # C before D: D reuses C's split/subagent calls via the cache (same request + seed)
            f = OUT / 'per-task' / f'{run}-{t["id"]}-{arm}.json'
            if f.exists(): continue
            r = execute(t, arm, client, 'strong', SAMPLING[run]); r['run'] = run
            f.write_text(json.dumps(r, ensure_ascii=False))
            print(f'{run} {t["id"]} {arm}: parts={r["parts_passed"]}/3 calls={r["total_calls"]} hits={r["cache_hits"]} '
                  f'tok={r["prompt_tokens"]}+{r["completion_tokens"]} s={r["wall_seconds"]:.1f}', flush=True)
print('done worker', a.worker)
