# Skills Hurt, and Subagents Bought No Quality Gain
### Across 40 compound jobs and three sampled runs, a direct call beat skill loading and tied an LLM-merged subagent workflow that used 3.8 times the tokens.

I reran my skills-versus-subagents experiment with a larger test set and repeated sampling. The result changed in an important way: skills were no longer a harmless extra. They made the model significantly worse. Subagents with an LLM merge still matched a direct call on quality, but at much higher token cost.

Version 2 used 40 compound jobs instead of 20. I kept the original 20 and generated 20 new math tasks and 20 new code tasks with reference-validated tests, paired with 20 new digest tasks. I ran only the stronger model, Qwen3-4B, because the 0.6B model scored 0% in every arm in v1. There was one temperature-0 reference run, with jobs 1–20 identical to v1 through the cache, and three sampled runs at temperature 0.7.

I also tightened the comparison between the two subagent arms. The deterministic-merge arm reused the LLM-merge arm's exact split and subagent outputs. That means their difference isolates the final merge step rather than mixing merge quality with different sampled upstream work.

Across the 120 sampled job-runs per arm, the direct call passed 66.7% of complete jobs. Subagents with an LLM merge passed 60.8%, skills passed 40.8%, and subagents with a code merge passed 31.7%.

![Headline v2 results for all four arms](../charts/v2/headline.png)

## The question stayed the same

Each job asked the model to do three unrelated things: solve a math problem, implement a Python function, and produce a tightly constrained news digest. Deterministic verifiers graded each part. A full pass required all three parts to pass.

I compared four arms:

- **A: one agent, no skills.** One call received the complete compound request.

- **B: one agent with progressive skill loading.** One call selected skills from an index. A second call received the request plus the selected skill instructions.

- **C: specialist subagents with an LLM merge.** An orchestrator split the request, category-specific subagents answered, and a final model call merged the outputs. The merger also saw the original request.

- **D: the same split and subagents with a code merge.** Code placed the available outputs under the required headings, with no final model call.

The expanded design gave me two views. The temperature-0 run is a stable reference. The three temperature-0.7 runs show how conclusions move under sampling. For pooled confidence intervals, I bootstrapped jobs as clusters, keeping each job's three runs together. For paired pooled comparisons, I averaged outcomes per job and used a sign-flip permutation test. I also used exact McNemar tests within each run.

## The direct call led the pooled result

In the temperature-0 reference run, A passed 67.5% of 40 jobs. C passed 55%, while B and D each passed 50%.

The sampled runs varied. A scored 62.5%, 62.5%, and 75%, for a range of 62.5–75%. B scored 32.5%, 52.5%, and 37.5%, a 32.5–52.5% range. C scored 65%, 60%, and 57.5%, a comparatively narrow 57.5–65% range. D scored 10%, 45%, and 40%, a 10–45% range that needs an important qualification below.

![Full-pass rate in each v2 run](../charts/v2/full-pass-by-run.png)

Pooling the three sampled runs, A passed 66.7% of job-runs, with a job-clustered 95% bootstrap interval of 54.2–79.2%. C passed 60.8% [47.5–72.5%]. B passed 40.8% [28.3–53.3%]. D passed 31.7% [21.7–41.7%].

Part-level pass rates were higher: 85.8% for A, 83.9% for C, 78.1% for B, and 48.9% for D. Broken out by category, A passed 92.5% of math parts, 87.5% of code parts, and 77.5% of digests. B reached 95%, 86.7%, and 52.5%. C reached 93.3%, 80%, and 78.3%. D reached 55%, 47.5%, and 44.2%.

![Pass rates for math, code, and digest parts](../charts/v2/quality-by-arm.png)

The new jobs were easier for the direct arm. Across all sampled runs, A passed 48.3% of jobs 1–20 and 85% of jobs 21–40. B remained low on both halves, at 35% and 46.7%. So the larger test set raised the absolute headline rate, but it does not explain away B's relative decline.

## Skill loading made the digest worse

B trailed A by 25.8 percentage points in the pooled result. On run-averaged outcomes, A beat B on 19 jobs, while B beat A on 3. The per-job sign-flip p-value was 0.00065, and the bootstrapped difference interval for B minus A was -38.3 to -13.3 points.

The damage was concentrated in the digest. Math was slightly better with skills, 95% versus 92.5%, and code was close, 86.7% versus 87.5%. Digest pass rate fell from 77.5% in A to 52.5% in B.

The failure details make that drop less abstract. Among B's digest failures, 28 were malformed JSON with garbled or missing keys and several simultaneous structural checks failing. A had none of those malformed-JSON failures. A's recorded digest failures were instead 19 word-limit failures, 7 title-length failures, and 1 required-content failure.

The selector also usually loaded everything. In the reference run, B loaded all three skills on 32 of 40 jobs and none on 7. Across sampled runs, the all-three counts were 38, 31, and 31; the none counts were 2, 8, and 8. This was mostly a test of adding three instruction files, not precise routing.

In v1, B was 5 points ahead of A, 45% versus 40%, within the noise on 20 jobs. That did not replicate. The larger repeated run found a substantial, statistically detectable loss. In this setup, extra procedural instructions appear to have made the constrained output format less reliable.

## Subagents still cost much more without improving quality

C was 5.8 points below A in the pooled sampled result. The bootstrapped interval for C minus A was -16.7 to +5.0 points, and the paired sign-flip p-value was 0.35. C beat A on 6 run-averaged jobs and lost on 11. I cannot distinguish that result from a quality tie.

The cost difference is clear. A used 721 tokens and 1 call per job. B used 1,423 tokens and 2 calls. C used 2,766 tokens and 3.85 calls. D used 1,585 tokens and 2.85 calls. C therefore used about 3.8 times A's tokens for no measured gain. B used about twice A's tokens while doing worse.

![Token cost and pooled quality](../charts/v2/cost-vs-quality.png)

![Prompt tokens, completion tokens, and calls per job](../charts/v2/calls-and-tokens.png)

This part of the v1 conclusion held. In v1, subagents used about 4.5 times the tokens for no gain; v2 says essentially the same thing with a somewhat smaller multiplier. The direct call remains the baseline I would choose for these short, separable jobs.

## The merge helped, but it was also a repair agent

C beat D by 29.2 pooled percentage points. On run-averaged outcomes, C beat D on 26 jobs and lost on none. The final model merge repaired far more parts than it damaged: fixes versus breaks were 15–1 in the reference run, 85–1 in s1, 18–0 in s2, and 24–0 in s3.

![Parts fixed and broken by the LLM merge](../charts/v2/merge-effect.png)

That supports the v1 observation that the LLM merge repaired more than it broke. But “merge” is an incomplete label here. C's final call saw the original request, so when the split failed it could solve the task again from source. D could only concatenate whatever survived upstream.

This mattered most in sampled run s1. The split failed on 33 of 40 jobs; 32 failures were JSON objects emitted one per line instead of the required list. The run used one seed for every request. Because llama.cpp re-seeds every request, the most likely explanation is that first-token draws were correlated across jobs, so the split repeatedly started in the same bad form. D collapsed to a 10% full-pass rate. C stayed at 65% because its merger could work from the original request.

The other sampled runs had only 5 and 8 split failures. Excluding s1, C passed 58.75% of 80 job-runs and D passed 42.5%. C beat D 6–0 on discordant jobs in s2, with McNemar p=0.031, and 7–0 in s3, with p=0.016. The merge still helped without the worst artifact, but the dramatic pooled C–D spread combines real repair value with a flawed seeding design.

## What held from v1, and what did not

The v1 headline was that all four arms sat at 40–45%, with no significant differences. Subagents used about 4.5 times the tokens for no gain, skills used about twice the tokens, and the LLM merge repaired more than it broke.

Only part of that survived. Subagents with an LLM merge still tied the direct call at much higher cost. Skills still roughly doubled tokens, but they now caused a significant quality loss rather than a small, noisy gain. The merge again repaired much more than it broke, although v2 makes clearer how often it was re-solving after an upstream failure. The claim that all approaches perform alike did not hold.

## Caveats

These are synthetic compound jobs whose parts are deliberately separable. That makes delegation easy in principle, but it also makes one direct prompt practical. Results could differ for long-context work, tool use, permissions, or tasks with genuine dependencies.

I tested one small local model. I did not rerun the 0.6B model because its 0% result in every v1 arm put it at the floor. A larger model might follow skill instructions and output schemas more reliably.

The sampled-run seeding correlated first-token draws, rather than deriving a seed per job and call. I report s1 as measured, but I treat D's 10–45% spread and the pooled C–D gap cautiously. The s2–s3 sensitivity result is the more useful check.

Subagent responses also had category-specific token caps, and truncations still occurred: 1 in s1, 4 in s2, 2 in s3, and 4 in the reference run. C's merge saw the original request, which gave it information and repair ability beyond the subagent outputs.

Finally, I do not compare wall-clock seconds. These runs used a shared CPU server with three parallel slots, so timing reflects contention and scheduling as much as workflow design. Tokens and calls are the cleaner cost measures here.

## What I would carry forward

- Start with a direct call and require measured evidence before adding skill text or orchestration.

- Test skills against output-format failures. More instructions can interfere with a constrained answer even when they help on individual content categories.

- Measure before and after the merge. A final model call may be combining answers, repairing them, or re-solving the original request.

- Use independent seeds per job and call. One seed per run turned a formatting tendency into a correlated pipeline failure.

- Choose subagents for a systems reason such as tools, isolation, permissions, or true parallel work, not because extra calls imply better answers.

My practical conclusion is narrower than “skills are bad” or “subagents never work.” On these 40 short compound jobs, the direct call was best overall. Skill loading hurt the constrained digest output, while subagents matched direct-call quality only when an expensive final call could repair or redo their work.

---
*Editor notes (remove before publishing): Alternative titles: “When Skills Made a Small Model Worse”; “Subagents Used 3.8× the Tokens and Tied One Call”*
