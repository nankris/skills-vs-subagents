"""Aggregate per-task JSON into CSVs + charts. Usage: python3 analyze.py --label full"""
import argparse, csv, json, math, glob, random
from pathlib import Path
from math import comb
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
ROOT = Path(__file__).resolve().parent
p = argparse.ArgumentParser(); p.add_argument('--label', default='full'); a = p.parse_args()
rows = [json.load(open(f)) for f in sorted(glob.glob(str(ROOT/'results'/a.label/'per-task'/'*.json')))]
OUT = ROOT/'results'/a.label; CH = ROOT/'charts'/a.label; CH.mkdir(parents=True, exist_ok=True)
ARMS = ['A', 'B', 'C', 'D']
NAMES = {'A': 'A: one agent, no skills', 'B': 'B: one agent + skills', 'C': 'C: subagents + LLM merge', 'D': 'D: subagents + code merge'}
CATS = ['math', 'code', 'digest']
models = [m for m in ['cheap', 'strong'] if any(r['model'] == m for r in rows)]
def wilson(k, n, z=1.96):
    if n == 0: return (0, 0)
    ph = k/n; d = 1+z*z/n; c = (ph+z*z/(2*n))/d; h = z*math.sqrt(ph*(1-ph)/n+z*z/(4*n*n))/d
    return max(0.0, c-h), min(1.0, c+h)
def mcnemar(b, c):
    n = b+c
    return 1.0 if n == 0 else min(1.0, 2*sum(comb(n, i) for i in range(min(b, c)+1))/2**n)
def w(name, recs):
    with open(OUT/name, 'w', newline='') as f:
        wr = csv.DictWriter(f, fieldnames=list(recs[0])); wr.writeheader(); wr.writerows(recs)
summ, paired, diag = [], [], []
by = {(r['model'], r['arm'], r['task_id']): r for r in rows}
for m in models:
    for arm in ARMS:
        rs = [r for r in rows if r['model'] == m and r['arm'] == arm]
        if not rs: continue
        n = len(rs); k = sum(r['full_pass'] for r in rs); lo, hi = wilson(k, n)
        s = dict(model=m, arm=arm, n=n, full_pass=k/n, ci_low=lo, ci_high=hi,
                 parts_pass=sum(r['parts_passed'] for r in rs)/(3*n))
        for c in CATS: s[f'{c}_pass'] = sum(r['grades'][c]['pass'] for r in rs)/n
        s.update(calls=sum(r['total_calls'] for r in rs)/n, prompt_tokens=sum(r['prompt_tokens'] for r in rs)/n,
                 completion_tokens=sum(r['completion_tokens'] for r in rs)/n,
                 tokens_per_task=sum(r['prompt_tokens']+r['completion_tokens'] for r in rs)/n,
                 seconds=sum(r['wall_seconds'] for r in rs)/n,
                 truncated_calls=sum(c['finish_reason'] == 'length' for r in rs for c in r['calls']))
        summ.append(s)
        d = dict(model=m, arm=arm, n=n)
        if arm == 'B':
            d['selection_parse_error'] = sum(r['diagnostics']['selection_parse_error'] for r in rs)
            d['loaded_all_3'] = sum(len(r['diagnostics']['loaded_skills']) == 3 for r in rs)
            d['loaded_none'] = sum(len(r['diagnostics']['loaded_skills']) == 0 for r in rs)
            d['mean_loaded'] = sum(len(r['diagnostics']['loaded_skills']) for r in rs)/n
        if arm in 'CD':
            d['split_parse_error'] = sum(r['diagnostics']['split_parse_error'] for r in rs)
            d['split_with_errors'] = sum(bool(r['diagnostics']['split_errors']) or r['diagnostics']['split_parse_error'] for r in rs)
            d['mean_subagents_run'] = sum(len(r['diagnostics']['subagent_outputs']) for r in rs)/n
            pre = [sum(g['pass'] for g in r['diagnostics']['premerge_grades'].values()) for r in rs]
            d['premerge_parts_pass'] = sum(pre)/(3*n)
            d['premerge_full_pass'] = sum(x == 3 for x in pre)/n
            if arm == 'C':
                d['merge_broke_parts'] = sum(max(0, x-r['parts_passed']) for x, r in zip(pre, rs))
                d['merge_fixed_parts'] = sum(max(0, r['parts_passed']-x) for x, r in zip(pre, rs))
        diag.append(d)
    for x, y in [('A', 'B'), ('A', 'C'), ('A', 'D'), ('B', 'C'), ('B', 'D'), ('C', 'D')]:
        ids = sorted({t for (mm, aa, t) in by if mm == m and aa == x} & {t for (mm, aa, t) in by if mm == m and aa == y})
        if not ids: continue
        wins = sum(by[m, y, t]['full_pass'] and not by[m, x, t]['full_pass'] for t in ids)
        loss = sum(by[m, x, t]['full_pass'] and not by[m, y, t]['full_pass'] for t in ids)
        pw = sum(by[m, y, t]['parts_passed'] for t in ids) - sum(by[m, x, t]['parts_passed'] for t in ids)
        diffs = [by[m, y, t]['parts_passed'] - by[m, x, t]['parts_passed'] for t in ids]
        rng = random.Random(0); boots = sorted(sum(rng.choice(diffs) for _ in diffs)/len(diffs) for _ in range(5000))
        paired.append(dict(model=m, base=x, arm=y, n=len(ids), wins=wins, losses=loss,
                           full_pass_diff=(wins-loss)/len(ids), mean_parts_diff=pw/len(ids),
                           parts_diff_ci_low=boots[124], parts_diff_ci_high=boots[4874], mcnemar_exact_p=mcnemar(wins, loss)))
w('summary.csv', summ); w('paired.csv', paired)
keys = sorted({k for d in diag for k in d}, key=lambda k: list(dict.fromkeys(k2 for d in diag for k2 in d)).index(k))
with open(OUT/'diagnostics.csv', 'w', newline='') as f:
    wr = csv.DictWriter(f, fieldnames=keys); wr.writeheader(); wr.writerows(diag)
w('per-task.csv', [dict(model=r['model'], task=r['task_id'], arm=r['arm'], full_pass=r['full_pass'], parts=r['parts_passed'],
    **{c: r['grades'][c]['pass'] for c in CATS}, calls=r['total_calls'], tokens=r['prompt_tokens']+r['completion_tokens'],
    seconds=round(r['wall_seconds'], 2)) for r in rows])
# charts
col = {'A': '#9e9e9e', 'B': '#1f77b4', 'C': '#ff7f0e', 'D': '#2ca02c'}
fig, axes = plt.subplots(1, len(models), figsize=(5.5*len(models), 4.2), squeeze=False)
for ax, m in zip(axes[0], models):
    ss = [s for s in summ if s['model'] == m]
    ax.bar([s['arm'] for s in ss], [100*s['full_pass'] for s in ss], color=[col[s['arm']] for s in ss],
           yerr=[[100*(s['full_pass']-s['ci_low']) for s in ss], [100*(s['ci_high']-s['full_pass']) for s in ss]], capsize=4)
    for i, s in enumerate(ss): ax.text(i, 100*s['full_pass']+2, f"{100*s['full_pass']:.0f}%", ha='center')
    ax.set_ylim(0, 105); ax.set_title(f'{m}: all 3 parts correct (n={ss[0]["n"]}, 95% CI)'); ax.set_ylabel('%')
fig.text(0.5, -0.02, ' | '.join(NAMES.values()), ha='center', fontsize=8); fig.tight_layout(); fig.savefig(CH/'full-pass.png', dpi=150, bbox_inches='tight'); plt.close(fig)
fig, axes = plt.subplots(1, len(models), figsize=(5.5*len(models), 4.2), squeeze=False)
for ax, m in zip(axes[0], models):
    ss = [s for s in summ if s['model'] == m]
    for j, c in enumerate(CATS):
        ax.bar([i+j*0.27 for i in range(len(ss))], [100*s[f'{c}_pass'] for s in ss], 0.27, label=c)
    ax.set_xticks([i+0.27 for i in range(len(ss))]); ax.set_xticklabels([s['arm'] for s in ss])
    ax.set_ylim(0, 105); ax.set_title(f'{m}: pass rate per sub-task'); ax.legend(fontsize=8)
fig.tight_layout(); fig.savefig(CH/'quality-by-arm.png', dpi=150); plt.close(fig)
fig, axes = plt.subplots(1, len(models), figsize=(5.5*len(models), 4.2), squeeze=False)
for ax, m in zip(axes[0], models):
    for s in [s for s in summ if s['model'] == m]:
        ax.scatter(s['tokens_per_task'], 100*s['full_pass'], s=80, color=col[s['arm']])
        ax.annotate(f"{s['arm']} ({s['calls']:.1f} calls)", (s['tokens_per_task'], 100*s['full_pass']), xytext=(5, 5), textcoords='offset points')
    ax.set_xlabel('tokens per task (prompt+completion)'); ax.set_ylabel('full pass %'); ax.set_title(f'{m}: cost vs quality'); ax.set_ylim(-5, 105)
fig.tight_layout(); fig.savefig(CH/'cost-vs-quality.png', dpi=150); plt.close(fig)
fig, ax = plt.subplots(figsize=(6.5, 4))
lab, pre, post = [], [], []
for m in models:
    dc = next((d for d in diag if d['model'] == m and d['arm'] == 'C'), None)
    sc = next((s for s in summ if s['model'] == m and s['arm'] == 'C'), None)
    if dc: lab.append(m); pre.append(100*dc['premerge_full_pass']); post.append(100*sc['full_pass'])
ax.bar([i-0.2 for i in range(len(lab))], pre, 0.4, label='subagent outputs, code-joined', color='#2ca02c')
ax.bar([i+0.2 for i in range(len(lab))], post, 0.4, label='after LLM merge', color='#ff7f0e')
for i in range(len(lab)): ax.text(i-0.2, pre[i]+2, f'{pre[i]:.0f}%', ha='center'); ax.text(i+0.2, post[i]+2, f'{post[i]:.0f}%', ha='center')
ax.set_xticks(range(len(lab))); ax.set_xticklabels(lab); ax.set_ylim(0, 105); ax.set_ylabel('full pass %'); ax.legend(); ax.set_title('Arm C: what the merge step did')
fig.tight_layout(); fig.savefig(CH/'merge-effect.png', dpi=150); plt.close(fig)

fig, axes = plt.subplots(1, len(models), figsize=(5.5*len(models), 4.2), squeeze=False)
for ax, m in zip(axes[0], models):
    ss = [s for s in summ if s['model'] == m]
    ax.bar([s['arm'] for s in ss], [s['prompt_tokens'] for s in ss], label='prompt tokens', color='#1f77b4')
    ax.bar([s['arm'] for s in ss], [s['completion_tokens'] for s in ss], bottom=[s['prompt_tokens'] for s in ss], label='completion tokens', color='#ff7f0e')
    for i, s in enumerate(ss): ax.text(i, s['tokens_per_task']+20, f"{s['calls']:.1f} calls", ha='center', fontsize=8)
    ax.set_title(f'{m}: tokens per task'); ax.legend(fontsize=8)
fig.tight_layout(); fig.savefig(CH/'calls-and-tokens.png', dpi=150); plt.close(fig)
fig, axes = plt.subplots(1, len(models), figsize=(5.5*len(models), 4.2), squeeze=False)
for ax, m in zip(axes[0], models):
    sc = next((s for s in summ if s['model'] == m and s['arm'] == 'C'), None); sd = next((s for s in summ if s['model'] == m and s['arm'] == 'D'), None)
    if not sc or not sd: continue
    for j, (s, lab) in enumerate([(sd, 'D: code merge'), (sc, 'C: LLM merge')]):
        v = [100*s[f'{c}_pass'] for c in CATS]
        ax.bar([i+j*0.4-0.2 for i in range(3)], v, 0.4, label=lab, color=col[s['arm']])
        for i, x in enumerate(v): ax.text(i+j*0.4-0.2, x+2, f'{x:.0f}', ha='center', fontsize=8)
    ax.set_xticks(range(3)); ax.set_xticklabels(CATS); ax.set_ylim(0, 110); ax.set_title(f'{m}: C (LLM merge) vs D (code join), % pass'); ax.legend(fontsize=8)
fig.tight_layout(); fig.savefig(CH/'merge-damage.png', dpi=150); plt.close(fig)
# table chart
cols = ['model', 'arm', 'n', 'full pass', '95% CI', 'parts', 'calls', 'tokens', 'sec']
cells = [[s['model'], NAMES[s['arm']], s['n'], f"{100*s['full_pass']:.0f}%", f"{100*s['ci_low']:.0f}-{100*s['ci_high']:.0f}%",
          f"{100*s['parts_pass']:.0f}%", f"{s['calls']:.1f}", f"{s['tokens_per_task']:.0f}", f"{s['seconds']:.0f}"] for s in summ]
fig, ax = plt.subplots(figsize=(11, 0.45*len(cells)+0.8)); ax.axis('off')
t = ax.table(cellText=cells, colLabels=cols, loc='center', cellLoc='center'); t.auto_set_font_size(False); t.set_fontsize(9); t.scale(1, 1.4)
t.auto_set_column_width(list(range(len(cols))))
fig.tight_layout(); fig.savefig(CH/'headline.png', dpi=150, bbox_inches='tight'); plt.close(fig)
print(open(OUT/'summary.csv').read()); print(open(OUT/'paired.csv').read()); print(open(OUT/'diagnostics.csv').read())
