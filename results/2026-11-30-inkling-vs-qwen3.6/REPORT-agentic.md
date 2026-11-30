# Inkling-2-Mini vs Qwen3.6-35B-A3B — agentic tool loop (agentic-hard)

**Question.** Should Inkling-2-Mini replace Qwen3.6-35B-A3B?

**Verdict.** No — solve rate is a tie (-6pp, CI includes zero); Inkling is 4.5x slower, 3x the tokens, and hits the turn cap.

## Setup

| | |
|---|---|
| Endpoint | mixed — `http://127.0.0.1:8801` (inkling-2-mini ON), `http://localhost:8001` (montimage-dgx-sp ON) |
| Tasks | 8 |
| Samples per task | 2 (⇒ 16 generations per run) |
| Concurrency | 4 |
| Metric | solve rate (predicate over the final workspace), with a 95% Wilson interval; efficiency reported separately |

## Headline

| Run | Solve rate (95% CI) | Efficiency | Tokens per task | Time per task |
|---|---|---|---|---|
| inkling-2-mini agentic-ON | 87.5 % (64–97) | 48.9 % | 25,296 in / 6,858 out | 241.1 s |
| qwen3.6-35b-a3b agentic-ON | 93.8 % (72–99) | 55.7 % | 13,298 in / 2,230 out | 54.1 s |

<sub>The bracket is the 95% Wilson interval of the solve rate, in points. *Efficiency* = par tool calls / calls actually used, capped at 1, on solved tasks only. It is reported beside the solve rate and never multiplied into it: par comes from an oracle and harnesses count calls differently, so it measures style as much as skill. *Tokens* and *time* are the mean per task attempt (input and output tokens as the endpoint or harness reported them; wall-clock seconds).</sub>

## At a glance

| # | Run | Harness · thinking | Solve rate | Efficiency | Tokens / task | Time / task |
|---|---|---|---|---|---|---|
| 1 | qwen3.6-35b-a3b agentic-ON | built-in loop · ON | `█████████▍` 94 % <sub>(72–99)</sub> | `█████▋░░░░` 56 % | `████▉░░░░░` 16k | `██▎░░░░░░░` 54 s |
| 2 | inkling-2-mini agentic-ON | built-in loop · ON | `████████▊░` 88 % <sub>(64–97)</sub> | `████▉░░░░░` 49 % | `██████████` 32k | `██████████` 241 s |

<sub>Solve-rate bars run 0–100 %, bracket = 95% interval. Token and time bars are scaled to the costliest row — shorter is cheaper.</sub>

```mermaid
quadrantChart
    title Solve rate vs tokens per task
    x-axis Cheaper --> Costlier - max 32k tok
    y-axis Lower solve rate --> Higher solve rate
    1: [0.48, 0.94]
    2: [0.96, 0.88]
```

```mermaid
quadrantChart
    title Solve rate vs time per task
    x-axis Cheaper --> Costlier - max 241 s
    y-axis Lower solve rate --> Higher solve rate
    1: [0.22, 0.94]
    2: [0.96, 0.88]
```

<sub>Points are the `#` column above. Up is better, left is cheaper: the top-left corner is the most solved for the least spent. Cost is scaled to the costliest run.</sub>

## Results

| Run | Solved | Efficiency | easy | medium | hard | Mean turns | Mean calls | Par | Valid calls | Turn-limit | Wall | Agent score |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| inkling-2-mini agentic-ON | 87.5 % | 48.9 % | — | — | 87.5 % | 10.6 | 14.2 | 5.9 | 95.6 % | 3 | 1,061 s | 42.8 |
| **qwen3.6-35b-a3b agentic-ON** | **93.8 %** | 55.7 % | — | — | 93.8 % | 7.8 | 11.8 | 5.9 | 95.8 % | 0 | 238 s | 52.2 |

<sub>*Solved* ranks the runs; *Efficiency* is reported beside it and only breaks exact ties. *Par* is measured by running each task's oracle, so it does not depend on the model. *Valid calls* = calls that did not error. *Turn-limit* = runs abandoned without finishing. *Agent score* = solved x efficiency, out of 100 — kept for comparison with earlier reports; it no longer ranks.</sub>

```mermaid
xychart-beta
    title "Solve rate (%)"
    x-axis ["inkling-2-mini ON", "montimage-dgx-sp ON"]
    y-axis "solved %" 0 --> 100
    bar [87.5, 93.75]
```

```mermaid
xychart-beta
    title "Cost of that accuracy — suite wall-clock (s)"
    x-axis ["inkling-2-mini ON", "montimage-dgx-sp ON"]
    y-axis "seconds" 0 --> 1220
    bar [1061, 238.1]
```

```mermaid
xychart-beta
    title "Cost of that accuracy — tokens per task (in + out)"
    x-axis ["inkling-2-mini ON", "montimage-dgx-sp ON"]
    y-axis "tokens" 0 --> 3.698e+04
    bar [3.215e+04, 1.553e+04]
```

```mermaid
xychart-beta
    title "Efficiency on solved tasks (par / calls, %)"
    x-axis ["inkling-2-mini ON", "montimage-dgx-sp ON"]
    y-axis "%" 0 --> 100
    bar [48.94, 55.72]
```

```mermaid
xychart-beta
    title "Mean tool calls per task"
    x-axis ["inkling-2-mini ON", "montimage-dgx-sp ON"]
    y-axis "calls" 0 --> 16.32
    bar [14.19, 11.81]
```

```mermaid
xychart-beta
    title "Valid tool-call rate (%)"
    x-axis ["inkling-2-mini ON", "montimage-dgx-sp ON"]
    y-axis "%" 0 --> 100
    bar [95.59, 95.77]
```

## By difficulty

| Run | easy | medium | hard |
|---|---|---|---|
| inkling-2-mini agentic-ON | — | — | `███████░` 88 % |
| qwen3.6-35b-a3b agentic-ON | — | — | `███████▌` 94 % |

## Task by task

<sub>Per-task solve rate (%). Tasks the runs disagree on are listed first, widest gap on top.</sub>

| Task | inkling-2-mini ON | montimage-dgx-sp ON |
|---|---|---|
| `perf_budget` | 🟥 0 | 🟩 100 |
| `hidden_spec_compliance` | 🟩 100 | 🟨 50 |

- 🟩 **every run solved** (6): `api_migration`, `cascading_failures`, `conflicting_docs`, `decoy_bug`, `generalise_migration`, `wrong_test_not_code`

## Where they disagree — qwen3.6-35b-a3b agentic-ON vs inkling-2-mini agentic-ON

| Task | qwen3.6-35b-a3b agentic-ON | inkling-2-mini agentic-ON | Winner |
|---|---|---|---|
| `hidden_spec_compliance` | 50 % | 100 % | inkling-2-mini agentic-ON |
| `perf_budget` | 100 % | 0 % | qwen3.6-35b-a3b agentic-ON |

## Cost per task

<sub>Mean per attempt: input / output tokens, then wall-clock seconds. *not reported* = no usage reported for that task; *–* = the run has no cost record for it.</sub>

| Task | inkling-2-mini agentic-ON | qwen3.6-35b-a3b agentic-ON |
|---|---|---|
| `api_migration` | 74,743 / 9,207 · 331.4 s | 21,062 / 1,513 · 38.5 s |
| `cascading_failures` | 21,215 / 1,863 · 67.1 s | 7,170 / 1,090 · 26.2 s |
| `conflicting_docs` | 10,814 / 3,576 · 116.0 s | 12,196 / 1,759 · 45.5 s |
| `decoy_bug` | 10,812 / 1,694 · 59.8 s | 6,619 / 935 · 22.1 s |
| `generalise_migration` | 13,876 / 2,836 · 93.3 s | 22,783 / 1,415 · 38.1 s |
| `hidden_spec_compliance` | 57,596 / 18,664 · 659.0 s | 9,818 / 7,142 · 166.4 s |
| `perf_budget` | 3,762 / 14,246 · 522.9 s | 9,662 / 1,747 · 47.8 s |
| `wrong_test_not_code` | 9,546 / 2,780 · 79.7 s | 17,076 / 2,242 · 48.1 s |

## Caveats

- 2 samples per task. Every solve rate carries a 95% Wilson interval over the generations behind it, and a margin between two runs is only a result when the 95% Newcombe interval of the difference excludes zero. The intervals treat each generation as independent; samples of one task are correlated, so with few tasks the true uncertainty is if anything wider. Raise `--samples` before calling a close race.
- Multi-turn agentic tool use against a sandboxed workspace. One-shot code generation is not exercised here.
- Success is decided by a predicate over the final workspace, never by what the model claims. Every task's oracle is verified to solve it first.
- A task abandoned at the turn limit counts as failed; raise `--max-turns` before concluding the model cannot do it.

## Raw data

- `inkling-2-mini-agentic-on.json` — inkling-2-mini agentic-ON
- `qwen3.6-35b-a3b-agentic-on.json` — qwen3.6-35b-a3b agentic-ON
