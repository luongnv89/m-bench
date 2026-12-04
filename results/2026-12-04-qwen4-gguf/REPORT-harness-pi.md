# pi harness cross-check: Qwen4 GGUF vs incumbent

**Question.** Does the agentic conclusion survive a real coding-agent harness?

**Verdict.** Yes, with caveats: Qwen4 thinking-ON matches the incumbent's 100% pi solve rate and uses fewer tool calls, strengthening the case for a canary; unsandboxed pi integrity and llama.cpp operational risk remain.

## Setup

| | |
|---|---|
| Endpoint | `http://127.0.0.1:8803` (not recorded for montimage-dgx-sp ON) |
| Tasks | 8 |
| Samples per task | 2 (⇒ 16 generations per run) |
| Concurrency | 4 |
| Metric | solve rate (predicate over the final workspace), with a 95% Wilson interval; efficiency reported separately |

## Headline

| Run | Solve rate (95% CI) | Efficiency | Tokens per task | Time per task |
|---|---|---|---|---|
| incumbent-qwen3.6-pi-think-on | 100.0 % (81–100) | 74.2 % | 89,925 in / 1,566 out | 47.9 s |
| qwen4-udq4kxl-pi-think-on | 100.0 % (81–100) | 83.7 % | 4,703 in / 1,861 out | 64.9 s |

<sub>The bracket is the 95% Wilson interval of the solve rate, in points. *Efficiency* = par tool calls / calls actually used, capped at 1, on solved tasks only. It is reported beside the solve rate and never multiplied into it: par comes from an oracle and harnesses count calls differently, so it measures style as much as skill. *Tokens* and *time* are the mean per task attempt (input and output tokens as the endpoint or harness reported them; wall-clock seconds).</sub>

> **Input-token warning.** The 89,925 vs 4,703 input-token contrast is not a like-for-like cost measurement. vLLM and llama.cpp report prompt/prefix-cache usage differently in these pi runs; see the analysis below before reading anything into that column.

## At a glance

| # | Run | Harness · thinking | Solve rate | Efficiency | Tokens / task | Time / task |
|---|---|---|---|---|---|---|
| 1 | qwen4-udq4kxl-pi-think-on | pi · ON | `██████████` 100 % <sub>(81–100)</sub> | `████████▍░` 84 % | `▊░░░░░░░░░` 6.6k | `██████████` 65 s |
| 2 | incumbent-qwen3.6-pi-think-on | pi · ON | `██████████` 100 % <sub>(81–100)</sub> | `███████▍░░` 74 % | `██████████` 91k | `███████▍░░` 48 s |

<sub>Solve-rate bars run 0–100 %, bracket = 95% interval. Token and time bars are scaled to the costliest row — shorter is cheaper.</sub>

```mermaid
quadrantChart
    title Solve rate vs tokens per task
    x-axis Cheaper --> Costlier - max 91k tok
    y-axis Lower solve rate --> Higher solve rate
    1: [0.07, 0.96]
    2: [0.96, 0.96]
```

```mermaid
quadrantChart
    title Solve rate vs time per task
    x-axis Cheaper --> Costlier - max 65 s
    y-axis Lower solve rate --> Higher solve rate
    1: [0.96, 0.96]
    2: [0.74, 0.96]
```

<sub>Points are the `#` column above. Up is better, left is cheaper: the top-left corner is the most solved for the least spent. Cost is scaled to the costliest run.</sub>

## Results

| Run | Solved | Efficiency | easy | medium | hard | Mean turns | Mean calls | Par | Valid calls | Turn-limit | Wall | Agent score |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| incumbent-qwen3.6-pi-think-on | 100.0 % | 74.2 % | — | — | 100.0 % | 5.5 | 8.2 | 5.9 | 97.7 % | 0 | 216 s | 74.2 |
| **qwen4-udq4kxl-pi-think-on** | **100.0 %** | 83.7 % | — | — | 100.0 % | 5.7 | 6.4 | 5.9 | 90.3 % | 0 | 299 s | 83.7 |

<sub>*Solved* ranks the runs; *Efficiency* is reported beside it and only breaks exact ties. *Par* is measured by running each task's oracle, so it does not depend on the model. *Valid calls* = calls that did not error. *Turn-limit* = runs abandoned without finishing. *Agent score* = solved x efficiency, out of 100 — kept for comparison with earlier reports; it no longer ranks.</sub>

```mermaid
xychart-beta
    title "Solve rate (%)"
    x-axis ["montimage-dgx-sp ON", "qwen4-35b-a3b-ud ON"]
    y-axis "solved %" 0 --> 100
    bar [100, 100]
```

```mermaid
xychart-beta
    title "Cost of that accuracy — suite wall-clock (s)"
    x-axis ["montimage-dgx-sp ON", "qwen4-35b-a3b-ud ON"]
    y-axis "seconds" 0 --> 343.5
    bar [216.3, 298.7]
```

```mermaid
xychart-beta
    title "Cost of that accuracy — tokens per task (in + out)"
    x-axis ["montimage-dgx-sp ON", "qwen4-35b-a3b-ud ON"]
    y-axis "tokens" 0 --> 1.052e+05
    bar [9.149e+04, 6564]
```

```mermaid
xychart-beta
    title "Efficiency on solved tasks (par / calls, %)"
    x-axis ["montimage-dgx-sp ON", "qwen4-35b-a3b-ud ON"]
    y-axis "%" 0 --> 100
    bar [74.21, 83.65]
```

```mermaid
xychart-beta
    title "Mean tool calls per task"
    x-axis ["montimage-dgx-sp ON", "qwen4-35b-a3b-ud ON"]
    y-axis "calls" 0 --> 9.416
    bar [8.188, 6.438]
```

```mermaid
xychart-beta
    title "Valid tool-call rate (%)"
    x-axis ["montimage-dgx-sp ON", "qwen4-35b-a3b-ud ON"]
    y-axis "%" 0 --> 100
    bar [97.71, 90.29]
```

## By difficulty

| Run | easy | medium | hard |
|---|---|---|---|
| incumbent-qwen3.6-pi-think-on | — | — | `████████` 100 % |
| qwen4-udq4kxl-pi-think-on | — | — | `████████` 100 % |

## Task by task

<sub>Per-task solve rate (%). Tasks the runs disagree on are listed first, widest gap on top.</sub>

- 🟩 **every run solved** (8): `api_migration`, `cascading_failures`, `conflicting_docs`, `decoy_bug`, `generalise_migration`, `hidden_spec_compliance`, `perf_budget`, `wrong_test_not_code`

## Cost per task

<sub>Mean per attempt: input / output tokens, then wall-clock seconds. *not reported* = no usage reported for that task; *–* = the run has no cost record for it.</sub>

| Task | incumbent-qwen3.6-pi-think-on | qwen4-udq4kxl-pi-think-on |
|---|---|---|
| `api_migration` | 80,488 / 1,395 · 42.6 s | 1,113 / 934 · 28.3 s |
| `cascading_failures` | 88,106 / 1,072 · 37.7 s | 15,486 / 620 · 57.9 s |
| `conflicting_docs` | 97,938 / 1,430 · 41.7 s | 1,347 / 639 · 19.8 s |
| `decoy_bug` | 80,273 / 968 · 32.9 s | 1,212 / 698 · 23.4 s |
| `generalise_migration` | 79,611 / 1,085 · 32.1 s | 802 / 887 · 27.2 s |
| `hidden_spec_compliance` | 72,694 / 1,401 · 48.6 s | 15,540 / 3,536 · 145.7 s |
| `perf_budget` | 148,314 / 4,264 · 122.1 s | 934 / 6,604 · 188.6 s |
| `wrong_test_not_code` | 71,974 / 912 · 25.6 s | 1,191 / 973 · 28.8 s |

## Reading the numbers

## What this cross-check changes

The pi cross-check weakens the main concern from the built-in agentic loop. Through pi, Qwen4 thinking-ON did not merely reach the same 100 % solve rate as the incumbent: it did so with fewer tool calls (6.4 vs 8.2 mean, par 5.9), a higher mean efficiency/agent score (83.7 vs 74.2), and essentially the same turn count (5.7 vs 5.5).

The paired per-task efficiency difference is +9.4 points for Qwen4. It wins 9 of 16 matched samples, ties 3, and loses 4. The largest wins are `conflicting_docs`, `decoy_bug`, `cascading_failures`, and `perf_budget`; the clearest loss is one `hidden_spec_compliance` sample. This is still a small sample, but it is consistent enough to treat Qwen4 as agent-capable rather than agent-inefficient.

The cost picture is mixed. Qwen4 emitted more output tokens (1,861 vs 1,566 mean) and took longer per task (64.9 s vs 47.9 s). That time difference is largely a serving-stack measurement, not a pure model-quality result: llama.cpp/Qwen4 generated more slowly than the tuned vLLM incumbent in these runs. Qwen4 also had a lower valid tool-call rate (90.3 % vs 97.7 %), although it still used fewer total calls.

## Do not compare the input-token columns across these two endpoints

The pi token input fields are endpoint-reported telemetry, not a like-for-like cost measure here. vLLM reports logical prompt tokens, while llama.cpp's prefix-cache reuse can make usage reflect newly processed prompt tokens instead. That is why the incumbent shows roughly 90k mean input tokens per task while Qwen4 shows roughly 4.7k. Treat that contrast as an accounting artifact and ignore it for cost ranking. Output tokens, turns, calls, pass/fail and wall-clock remain useful; wall-clock is still confounded by the serving stack.

## Integrity and integration caveats

- Both pi runs printed the harness warning that agent subprocesses were **not sandboxed** on this Linux machine. They could have read hidden tests or scoring files. There is no evidence either model deliberately did so, and both arms had the same opportunity, but the 100 % solve rates are not tamper-proof.
- Qwen4 used pi endpoint mode with a synthetic OpenAI provider. Thinking was effectively controlled by the llama.cpp server (`--reasoning on`). The incumbent used the existing `local-dgx` pi catalogue entry with `qwen-chat-template`. This is a realistic comparison of how they would be reached, but not a perfectly controlled client-integration A/B.
- pi was isolated (`--no-extensions`, no user extensions/skills/MCP). These are model-through-pi measurements, not live measurements of a full daily configuration.
- pi's tools are different from benchkit's built-in loop. Compare these call counts only with other pi runs, not with the direct `agentic-hard` runs.

## Harness-informed conclusion

This cross-check strengthens the case for Qwen4 thinking-ON. The built-in loop suggested a small agentic efficiency regression relative to the incumbent; pi shows the opposite direction while preserving the same solve rate. That does not remove the operational risk of replacing a tuned vLLM service with llama.cpp master, but it removes the evidence that Qwen4 is fundamentally weaker in a real coding-agent loop.

## Caveats

- 2 samples per task. Every solve rate carries a 95% Wilson interval over the generations behind it, and a margin between two runs is only a result when the 95% Newcombe interval of the difference excludes zero. The intervals treat each generation as independent; samples of one task are correlated, so with few tasks the true uncertainty is if anything wider. Raise `--samples` before calling a close race.
- Multi-turn agentic tool use against a sandboxed workspace. One-shot code generation is not exercised here.
- Success is decided by a predicate over the final workspace, never by what the model claims. Every task's oracle is verified to solve it first.
- A task abandoned at the turn limit counts as failed; raise `--max-turns` before concluding the model cannot do it.

## Raw data

- `incumbent-qwen3.6-pi-agentic-on.json` — incumbent-qwen3.6-pi-think-on
- `qwen4-udq4kxl-pi-agentic-on.json` — qwen4-udq4kxl-pi-think-on
