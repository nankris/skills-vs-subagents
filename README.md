# Skills vs subagents

A local-model experiment compares direct prompting, skill instructions, and specialist subagents on compound math, code, and digest tasks.

**Write-up:** *Skills Hurt, and Subagents Bought No Quality Gain* (draft, not yet published) on [Tech in General](https://nandigamharikrishna.substack.com).

## Question

Do skill instructions or specialist subagents improve complete-task accuracy enough to justify their extra calls and tokens? A is a direct call; B selects and loads skills before answering; C splits the work among specialists and uses a model to merge; D uses the same specialist outputs with a deterministic merge.

## Setup

The original comparison used Qwen3-0.6B and Qwen3-4B-Instruct-2507 with llama.cpp on a shared CPU server. Each of 20 compound jobs combined a math, Python, and fictional-news digest task. The expanded comparison used 40 jobs with the stronger model: a temperature-0 reference and three temperature-0.7 sampled runs. The original reference reused cached calls. Each part has a deterministic verifier; a complete pass requires all parts to pass. The split cap was increased to 1200 tokens after truncation, the model merge sees the original request, and skill selection accepts descriptions after skill names. See [the draft](blog/DRAFT.md) for methods.

## Results

The following pooled sampled results are copied from [results/v2/pooled-sampled.csv](results/v2/pooled-sampled.csv); rates and token counts below are the values in that file, not rounded estimates. Each arm covers 40 jobs across 3 runs (120 job-runs).

| Arm | Full pass | Tokens per job | Calls per job |
| --- | ---: | ---: | ---: |
| A: direct | 0.6666666666666667 | 721.2166666666667 | 1.0 |
| B: skills | 0.4083333333333333 | 1423.2083333333333 | 2.0 |
| C: model merge | 0.6083333333333333 | 2766.1833333333334 | 3.85 |
| D: code merge | 0.31666666666666665 | 1584.9583333333333 | 2.85 |

## Reproduce

Python and the packages in `requirements.txt` are required. The committed graded observations can be analyzed offline on CPU, with no model or API. These commands write tables and charts, so use a copy to preserve the originals:

```sh
cp -R . /tmp/skills-analysis
cd /tmp/skills-analysis
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
python3 analyze_v2.py
python3 analyze.py --label full
python3 analyze.py --label smoke
```

Installing dependencies requires access to a package source unless they are already installed. Inference requires independently obtaining the original task suite, model weights and a llama.cpp-compatible server; no paid API is required. The original suite is not included, and its public location has not been established, so a fresh clone alone cannot reproduce inference. Once its JSONL is available, start compatible servers on the ports in `harness/client.py`, set the model names to match their server aliases, and run from the repository root:

```sh
export TASK_SUITE="<path to original suite JSONL>"
export CHEAP_MODEL="<cheap server model alias>"
export STRONG_MODEL="<strong server model alias>"
python3 run.py --models cheap strong --label new-run
python3 analyze.py --label new-run
python3 run_v2.py --label new-v2
```

These runners reuse existing result files and caches. Use new labels for new observations; the expanded runner also imports the original cache for its reference. `tasks/make_v2_tasks.py` additionally requires `DIGEST_TASKS` pointing to its source digest JSONL. The expanded task file is already included. Code-answer verification executes generated Python in a subprocess with a timeout; use an isolated environment for untrusted model output.

## Repository layout

- `experiment.py`, `run.py`, `run_v2.py`: experiment and runners.
- `harness/`, `skills/`, `tasks/`: client, grading code, model instructions, and expanded tasks.
- `results/`, `charts/`: committed observations, analysis, and figures.
- `analyze.py`, `analyze_v2.py`: table and chart generation.
- `blog/`: write-up draft.

## Licences

Code is [MIT](LICENSE). The model cards for [Qwen3-0.6B](https://huggingface.co/Qwen/Qwen3-0.6B) and [Qwen3-4B-Instruct-2507](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507) state Apache-2.0; check the terms of the specific quantized distributions. The tasks are original experiment material, not an external dataset. Model weights, inference software, and the original task suite are not redistributed here.

## Caveats

This is a small, hand-authored task suite and one model family, not a general comparison of agent architectures. Sampled runs reuse a seed across requests; one run had widespread split failures, plausibly caused by correlated server reseeding. The model merger saw the original task and could repair failed splits, so its advantage over concatenation is not solely formatting. The expanded tasks were easier for the direct arm, and digest format may interact with skill instructions. CPU contention makes latency comparisons unreliable. The original suite and source digest tasks are unavailable in this clone; the proposed GPU replication is unfinished. The committed smoke paired table has an older schema than the current analyzer, although its shared numeric values match.
