"""v2 analysis: ref (temp 0) + 3 sampled runs (temp 0.7). Writes results/v2/*.csv and charts/v2/*.png."""
import csv, json, glob, math, random
from math import comb
from pathlib import Path
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
ROOT = Path(__file__).resolve().parent; OUT = ROOT/'results/v2'; CH = ROOT/'charts/v2'; CH.mkdir(parents=True, exist_ok=True)
ARMS = ['A', 'B', 'C', 'D']; CATS = ['math', 'code', 'digest']; SAMPLED = ['s1', 's2', 's3']
NAMES = {'A': 'A: one agent, no skills', 'B': 'B: one agent + skills', 'C': 'C: subagents + LLM merge', 'D': 'D: subagents + code merge'}
COL = {'A': '#9e9e9e', 'B': '#1f77b4', 'C': '#ff7f0e', 'D': '#2ca02c'}
R = [json.load(open(f)) for f in sorted(glob.glob(str(OUT/'per-task/*.json')))]
by = {(r['run'], r['arm'], r['task_id']): r for r in R}
runs = [x for x in ['ref'] + SAMPLED if any(r['run'] == x for r in R)]
jobs = sorted({r['task_id'] for r in R})
def complete_jobs(rs):  # jobs that have all 4 arms in every listed run
    return [j for j in jobs if all((x, a, j) in by for x in rs for a in ARMS)]
def wilson(k, n, z=1.96):
    if not n: return 0, 0
    p = k/n; d = 1+z*z/n; c = (p+z*z/(2*n))/d; h = z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/d
    return max(0, c-h), min(1, c+h)
def mcnemar(b, c):
    n = b+c
    return 1.0 if n == 0 else min(1.0, 2*sum(comb(n, i) for i in range(min(b, c)+1))/2**n)
def boot(values_by_job, B=5000, seed=0):  # job-clustered bootstrap of a mean
    rng = random.Random(seed); keys = list(values_by_job); n = len(keys)
    ms = sorted(sum(values_by_job[rng.choice(keys)] for _ in range(n))/n for _ in range(B))
    return ms[int(.025*B)], ms[int(.975*B)-1]
def signflip_p(diffs, B=20000, seed=0):  # paired permutation test on per-job differences
    rng = random.Random(seed); obs = abs(sum(diffs)); hits = 0
    for _ in range(B):
        if abs(sum(d if rng.random() < .5 else -d for d in diffs)) >= obs - 1e-12: hits += 1
    return hits/B
def w(name, rows):
    with open(OUT/name, 'w', newline='') as f:
        wr = csv.DictWriter(f, fieldnames=list(rows[0])); wr.writeheader(); wr.writerows(rows)
# per-run summary
per_run = []
for x in runs:
    js = complete_jobs([x])
    for a in ARMS:
        rs = [by[x, a, j] for j in js]; n = len(rs); k = sum(r['full_pass'] for r in rs); lo, hi = wilson(k, n)
        per_run.append(dict(run=x, arm=a, n=n, full_pass=k/n if n else 0, ci_low=lo, ci_high=hi,
            parts_pass=sum(r['parts_passed'] for r in rs)/(3*n) if n else 0,
            **{f'{c}_pass': sum(r['grades'][c]['pass'] for r in rs)/n if n else 0 for c in CATS},
            calls=sum(r['total_calls'] for r in rs)/n if n else 0,
            tokens_per_job=sum(r['prompt_tokens']+r['completion_tokens'] for r in rs)/n if n else 0,
            completion_tokens=sum(r['completion_tokens'] for r in rs)/n if n else 0))
w('per-run-summary.csv', per_run)
# pooled sampled runs (jobs complete in all 3 sampled runs)
sr = [x for x in SAMPLED if x in runs]; pj = complete_jobs(sr) if sr else []
pooled, spread = [], []
for a in ARMS:
    if not pj: break
    per_job = {j: sum(by[x, a, j]['full_pass'] for x in sr)/len(sr) for j in pj}
    parts_job = {j: sum(by[x, a, j]['parts_passed'] for x in sr)/(3*len(sr)) for j in pj}
    m = sum(per_job.values())/len(pj); lo, hi = boot(per_job)
    plo, phi = boot(parts_job)
    rates = [sum(by[x, a, j]['full_pass'] for j in pj)/len(pj) for x in sr]
    rs = [by[x, a, j] for x in sr for j in pj]
    pooled.append(dict(arm=a, jobs=len(pj), runs=len(sr), job_runs=len(rs), full_pass=m, ci_low=lo, ci_high=hi,
        parts_pass=sum(parts_job.values())/len(pj), parts_ci_low=plo, parts_ci_high=phi,
        **{f'{c}_pass': sum(r['grades'][c]['pass'] for r in rs)/len(rs) for c in CATS},
        run_min=min(rates), run_max=max(rates), run_sd=(sum((r-m)**2 for r in rates)/(len(rates)-1))**.5 if len(rates) > 1 else 0,
        calls=sum(r['total_calls'] for r in rs)/len(rs), prompt_tokens=sum(r['prompt_tokens'] for r in rs)/len(rs),
        completion_tokens=sum(r['completion_tokens'] for r in rs)/len(rs),
        tokens_per_job=sum(r['prompt_tokens']+r['completion_tokens'] for r in rs)/len(rs),
        jobs_always_pass=sum(v == 1 for v in per_job.values()), jobs_never_pass=sum(v == 0 for v in per_job.values())))
    for x, rate in zip(sr, rates): spread.append(dict(arm=a, run=x, full_pass=rate))
if pooled: w('pooled-sampled.csv', pooled); w('run-spread.csv', spread)
# paired comparisons
paired = []
PAIRS = [('A', 'B'), ('A', 'C'), ('A', 'D'), ('B', 'C'), ('B', 'D'), ('C', 'D')]
for x in runs:
    js = complete_jobs([x])
    for b, c in PAIRS:
        wins = sum(by[x, c, j]['full_pass'] and not by[x, b, j]['full_pass'] for j in js)
        loss = sum(by[x, b, j]['full_pass'] and not by[x, c, j]['full_pass'] for j in js)
        paired.append(dict(scope=x, base=b, arm=c, jobs=len(js), wins=wins, losses=loss, diff=(wins-loss)/len(js), p=mcnemar(wins, loss), test='McNemar exact'))
for b, c in PAIRS:
    if not pj: break
    d = {j: sum(by[x, c, j]['full_pass'] - by[x, b, j]['full_pass'] for x in sr)/len(sr) for j in pj}
    lo, hi = boot(d); dp = {j: sum(by[x, c, j]['parts_passed'] - by[x, b, j]['parts_passed'] for x in sr)/len(sr) for j in pj}
    plo, phi = boot(dp)
    paired.append(dict(scope='pooled s1-s3', base=b, arm=c, jobs=len(pj), wins=sum(v > 0 for v in d.values()), losses=sum(v < 0 for v in d.values()),
        diff=sum(d.values())/len(pj), p=signflip_p(list(d.values())), test=f'per-job sign-flip permutation; boot CI [{lo:.3f}, {hi:.3f}]; parts diff {sum(dp.values())/len(pj):.3f} [{plo:.3f}, {phi:.3f}]'))
w('paired.csv', paired)
# merge diagnostics (C) and skill selection (B), pooled over sampled runs
diag = []
for x in runs:
    js = complete_jobs([x])
    cs = [by[x, 'C', j] for j in js]; bs = [by[x, 'B', j] for j in js]
    pre = [sum(g['pass'] for g in r['diagnostics']['premerge_grades'].values()) for r in cs]
    diag.append(dict(run=x, jobs=len(js), split_failed=sum(r['diagnostics']['split_parse_error'] or bool(r['diagnostics']['split_errors']) for r in cs),
        merge_fixed_parts=sum(max(0, r['parts_passed']-p) for r, p in zip(cs, pre)), merge_broke_parts=sum(max(0, p-r['parts_passed']) for r, p in zip(cs, pre)),
        subagent_truncations=sum(c['finish_reason'] == 'length' for r in cs for c in r['calls'] if c['stage'].startswith('subagent')),
        b_loaded_all3=sum(len(r['diagnostics']['loaded_skills']) == 3 for r in bs), b_loaded_none=sum(len(r['diagnostics']['loaded_skills']) == 0 for r in bs)))
w('diagnostics.csv', diag)
# ---- charts
if pooled:
    cells = []
    ref = {r['arm']: r for r in per_run if r['run'] == 'ref'}
    for p_ in pooled:
        a = p_['arm']; rr = ref.get(a)
        cells.append([NAMES[a], f"{100*rr['full_pass']:.1f}% (n={rr['n']})" if rr else '-', f"{100*p_['full_pass']:.1f}%",
                      f"{100*p_['ci_low']:.0f}-{100*p_['ci_high']:.0f}%", f"{100*p_['run_min']:.0f}-{100*p_['run_max']:.0f}%",
                      f"{100*p_['parts_pass']:.1f}%", f"{p_['calls']:.1f}", f"{p_['tokens_per_job']:,.0f}"])
    cols = ['arm', 'temp 0 full pass', 'temp 0.7 pooled\nfull pass', 'pooled 95% CI\n(job bootstrap)', 'range across\n3 runs', 'parts passed\n(pooled)', 'calls/job', 'tokens/job']
    fig, ax = plt.subplots(figsize=(13, 2.3)); ax.axis('off')
    t = ax.table(cellText=cells, colLabels=cols, loc='center', cellLoc='center', colWidths=[0.22, 0.11, 0.11, 0.11, 0.1, 0.1, 0.07, 0.08]); t.auto_set_font_size(False); t.set_fontsize(9); t.scale(1, 2.1)
    fig.savefig(CH/'headline.png', dpi=160, bbox_inches='tight'); plt.close(fig)
    # full pass per run + pooled
    fig, ax = plt.subplots(figsize=(9, 4.4)); width = 0.16
    labels = runs + ['pooled']
    for i, a in enumerate(ARMS):
        vals = [100*next(r['full_pass'] for r in per_run if r['run'] == x and r['arm'] == a) for x in runs] + [100*pooled[i]['full_pass']]
        xs = [k + (i-1.5)*width for k in range(len(labels))]
        ax.bar(xs, vals, width, color=COL[a], label=NAMES[a])
        ax.errorbar(xs[-1], vals[-1], yerr=[[vals[-1]-100*pooled[i]['ci_low']], [100*pooled[i]['ci_high']-vals[-1]]], color='k', capsize=3)
    ax.set_xticks(range(len(labels))); ax.set_xticklabels(['temp 0 (ref)' if x == 'ref' else (f'temp 0.7 {x}' if x != 'pooled' else 'pooled s1-s3') for x in labels])
    ax.set_ylim(0, 100); ax.set_ylabel('full pass % (all 3 parts)'); ax.set_title(f'Qwen3-4B, {len(pj)} compound jobs: full pass per run'); ax.legend(fontsize=8, ncol=2)
    fig.tight_layout(); fig.savefig(CH/'full-pass-by-run.png', dpi=160); plt.close(fig)
    # per-part pooled
    fig, ax = plt.subplots(figsize=(8, 4.2))
    for j, c in enumerate(CATS):
        vals = [100*p_[f'{c}_pass'] for p_ in pooled]
        ax.bar([i+(j-1)*0.27 for i in range(4)], vals, 0.27, label=c)
        for i, v in enumerate(vals): ax.text(i+(j-1)*0.27, v+1.5, f'{v:.0f}', ha='center', fontsize=7)
    ax.set_xticks(range(4)); ax.set_xticklabels(ARMS); ax.set_ylim(0, 105); ax.set_ylabel('% of job-runs passing'); ax.legend(fontsize=8)
    ax.set_title('Pass rate per sub-task, pooled temp-0.7 runs'); fig.tight_layout(); fig.savefig(CH/'quality-by-arm.png', dpi=160); plt.close(fig)
    # cost vs quality
    fig, ax = plt.subplots(figsize=(7.5, 4.4))
    for p_ in pooled:
        ax.errorbar(p_['tokens_per_job'], 100*p_['full_pass'], yerr=[[100*(p_['full_pass']-p_['ci_low'])], [100*(p_['ci_high']-p_['full_pass'])]], fmt='o', color=COL[p_['arm']], capsize=4, ms=9)
        ax.annotate(f"{p_['arm']} ({p_['calls']:.1f} calls)", (p_['tokens_per_job'], 100*p_['full_pass']), xytext=(8, 4), textcoords='offset points')
    ax.set_xlabel('tokens per job (prompt + completion)'); ax.set_ylabel('pooled full pass % (95% CI)'); ax.set_ylim(0, 100)
    ax.set_title('Cost vs quality, pooled temp-0.7 runs'); fig.tight_layout(); fig.savefig(CH/'cost-vs-quality.png', dpi=160); plt.close(fig)
    # tokens stacked
    fig, ax = plt.subplots(figsize=(7, 4.2))
    ax.bar(ARMS, [p_['prompt_tokens'] for p_ in pooled], label='prompt', color='#1f77b4')
    ax.bar(ARMS, [p_['completion_tokens'] for p_ in pooled], bottom=[p_['prompt_tokens'] for p_ in pooled], label='completion', color='#ff7f0e')
    for i, p_ in enumerate(pooled): ax.text(i, p_['tokens_per_job']+40, f"{p_['tokens_per_job']:,.0f}\n{p_['calls']:.1f} calls", ha='center', fontsize=8)
    ax.set_ylabel('mean tokens per job'); ax.set_title('Tokens per job, pooled temp-0.7 runs'); ax.legend(fontsize=8); ax.set_ylim(0, max(p_['tokens_per_job'] for p_ in pooled)*1.2)
    fig.tight_layout(); fig.savefig(CH/'calls-and-tokens.png', dpi=160); plt.close(fig)
    # merge effect per run
    fig, ax = plt.subplots(figsize=(7.5, 4.2))
    xs = range(len(diag))
    ax.bar([i-0.2 for i in xs], [d['merge_fixed_parts'] for d in diag], 0.4, label='parts fixed by LLM merge', color='#2ca02c')
    ax.bar([i+0.2 for i in xs], [d['merge_broke_parts'] for d in diag], 0.4, label='parts broken by LLM merge', color='#d62728')
    for i, d in enumerate(diag):
        ax.text(i-0.2, d['merge_fixed_parts']+0.3, d['merge_fixed_parts'], ha='center'); ax.text(i+0.2, d['merge_broke_parts']+0.3, d['merge_broke_parts'], ha='center')
    ax.set_xticks(list(xs)); ax.set_xticklabels([d['run'] for d in diag]); ax.set_ylabel(f'parts (out of {3*len(pj)} per run)')
    ax.set_title('Arm C: what the merge step did, per run'); ax.legend(fontsize=8); fig.tight_layout(); fig.savefig(CH/'merge-effect.png', dpi=160); plt.close(fig)
for name in ['per-run-summary.csv', 'pooled-sampled.csv', 'paired.csv', 'diagnostics.csv']:
    if (OUT/name).exists(): print('==', name); print((OUT/name).read_text())
