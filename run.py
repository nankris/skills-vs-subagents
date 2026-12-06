"""Run all arms for the chosen models; resumable (JSONL model cache + per-result files).

Usage: python3 run.py --models cheap strong [--limit N] [--arms A B C D] [--label full]
"""
import argparse, json, sys
from pathlib import Path
from experiment import ROOT, ARMS, compound_tasks, execute, ModelClient, DEFAULT_BACKENDS

p = argparse.ArgumentParser()
p.add_argument('--models', nargs='+', default=['cheap', 'strong'])
p.add_argument('--arms', nargs='+', default=list(ARMS))
p.add_argument('--limit', type=int)
p.add_argument('--label', default='full')
a = p.parse_args()
tasks = compound_tasks()[:a.limit]
out = ROOT / 'results' / a.label / 'per-task'
out.mkdir(parents=True, exist_ok=True)
for model in a.models:
    client = ModelClient(**DEFAULT_BACKENDS[model], cache=ROOT / 'results' / f'cache-{model}.jsonl', timeout=300, retries=7)
    for t in tasks:
        for arm in a.arms:
            f = out / f'{model}-{t["id"]}-{arm}.json'
            if f.exists():
                continue
            r = execute(t, arm, client, model)
            f.write_text(json.dumps(r, ensure_ascii=False))
            print(f'{model} {t["id"]} {arm}: parts={r["parts_passed"]}/3 calls={r["total_calls"]} '
                  f'tok={r["prompt_tokens"]}+{r["completion_tokens"]} s={r["wall_seconds"]:.1f}', flush=True)
print('done', a.label)
