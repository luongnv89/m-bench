# Inkling-2-Mini vs Qwen3.6-35B-A3B — one-shot coding (all)

**Question.** Should Inkling-2-Mini replace Qwen3.6-35B-A3B?

**Verdict.** No — pass@1 is a statistical tie (+9pp, CI includes zero); Inkling is 28% slower per token.

## Setup

| | |
|---|---|
| Endpoint | mixed — `http://127.0.0.1:8801` (inkling-2-mini ON), `http://localhost:8001` (montimage-dgx-sp ON) |
| Tasks | 28 |
| Samples per task | 2 (⇒ 56 generations per run) |
| Concurrency | 4 |
| Metric | pass@1 over hidden executable unit tests, with a 95% Wilson interval |

## Headline

| Run | pass@1 (95% CI) | Tokens per task | Time per task |
|---|---|---|---|---|
| inkling-2-mini think-ON | 91.1 % (81–96) | 151 in / 4,473 out | 132.0 s |
| qwen3.6-35b-a3b think-ON | 82.1 % (70–90) | 136 in / 6,711 out | 142.6 s |

<sub>The bracket is the 95% Wilson interval of the solve rate, in points. *Tokens* and *time* are the mean per task attempt (input and output tokens as the endpoint or harness reported them; wall-clock seconds).</sub>

## At a glance

| # | Run | Harness · thinking | pass@1 | Tokens / task | Time / task |
|---|---|---|---|---|---|
| 1 | inkling-2-mini think-ON | built-in loop · ON | `█████████▏` 91 % <sub>(81–96)</sub> | `██████▊░░░` 4.6k | `█████████▎` 132 s |
| 2 | qwen3.6-35b-a3b think-ON | built-in loop · ON | `████████▎░` 82 % <sub>(70–90)</sub> | `██████████` 6.8k | `██████████` 143 s |

<sub>Solve-rate bars run 0–100 %, bracket = 95% interval. Token and time bars are scaled to the costliest row — shorter is cheaper.</sub>

```mermaid
quadrantChart
    title pass@1 vs tokens per task
    x-axis Cheaper --> Costlier - max 6.8k tok
    y-axis Lower pass@1 --> Higher pass@1
    1: [0.68, 0.91]
    2: [0.96, 0.82]
```

```mermaid
quadrantChart
    title pass@1 vs time per task
    x-axis Cheaper --> Costlier - max 143 s
    y-axis Lower pass@1 --> Higher pass@1
    1: [0.93, 0.91]
    2: [0.96, 0.82]
```

<sub>Points are the `#` column above. Up is better, left is cheaper: the top-left corner is the most solved for the least spent. Cost is scaled to the costliest run.</sub>

## Results

| Run | pass@1 | easy | medium | hard | Wall | Mean out tok | Truncated | tok/s |
|---|---|---|---|---|---|---|---|---|
| **inkling-2-mini think-ON** | **91.1 %** | 100.0 % | 93.8 % | 87.5 % | 2,006 s | 4,473 | 1 | 34.0 |
| qwen3.6-35b-a3b think-ON | 82.1 % | 100.0 % | 87.5 % | 75.0 % | 2,051 s | 6,711 | 3 | 47.0 |

```mermaid
xychart-beta
    title "pass@1 (%)"
    x-axis ["inkling-2-mini ON", "montimage-dgx-sp ON"]
    y-axis "pass@1 %" 0 --> 100
    bar [91.07, 82.14]
```

```mermaid
xychart-beta
    title "Cost of that accuracy — suite wall-clock (s)"
    x-axis ["inkling-2-mini ON", "montimage-dgx-sp ON"]
    y-axis "seconds" 0 --> 2359
    bar [2006, 2051]
```

```mermaid
xychart-beta
    title "Cost of that accuracy — tokens per task (in + out)"
    x-axis ["inkling-2-mini ON", "montimage-dgx-sp ON"]
    y-axis "tokens" 0 --> 7874
    bar [4624, 6847]
```

```mermaid
xychart-beta
    title "Mean output tokens per answer"
    x-axis ["inkling-2-mini ON", "montimage-dgx-sp ON"]
    y-axis "tokens" 0 --> 7718
    bar [4473, 6711]
```

## By difficulty

| Run | easy | medium | hard |
|---|---|---|---|
| inkling-2-mini think-ON | `████████` 100 % | `███████▌` 94 % | `███████░` 88 % |
| qwen3.6-35b-a3b think-ON | `████████` 100 % | `███████░` 88 % | `██████░░` 75 % |

## Task by task

<sub>Per-task solve rate (%). Tasks the runs disagree on are listed first, widest gap on top.</sub>

| Task | inkling-2-mini ON | montimage-dgx-sp ON |
|---|---|---|
| `sql_select` | 🟩 100 | 🟥 0 |
| `bigint_div` | 🟩 100 | 🟨 50 |
| `diff_lines` | 🟩 100 | 🟨 50 |
| `json5_parse` | 🟨 50 | 🟥 0 |
| `lru_cache` | 🟩 100 | 🟨 50 |
| `retry_decorator` | 🟩 100 | 🟨 50 |
| `running_median` | 🟨 50 | 🟩 100 |
| `unify` | 🟨 50 | 🟩 100 |

- 🟩 **every run solved** (19): `balanced`, `edit_distance`, `expr_eval`, `flatten_json`, `merge_intervals`, `range_module`, `rate_limiter`, `regex_match`, `roman`, `sql_parse`, `topo_batches`, `topo_sort`, `two_sum`, `tx_dict`, `version_cmp`, `weighted_intervals`, `word_freq`, `word_ladder`, `wrap_min_raggedness`
- 🟥 **every run failed** (1): `cron_next`

## Where they disagree — inkling-2-mini think-ON vs qwen3.6-35b-a3b think-ON

| Task | inkling-2-mini think-ON | qwen3.6-35b-a3b think-ON | Winner |
|---|---|---|---|
| `bigint_div` | 100 % | 50 % | inkling-2-mini think-ON |
| `diff_lines` | 100 % | 50 % | inkling-2-mini think-ON |
| `json5_parse` | 50 % | 0 % | inkling-2-mini think-ON |
| `lru_cache` | 100 % | 50 % | inkling-2-mini think-ON |
| `retry_decorator` | 100 % | 50 % | inkling-2-mini think-ON |
| `running_median` | 50 % | 100 % | qwen3.6-35b-a3b think-ON |
| `sql_select` | 100 % | 0 % | inkling-2-mini think-ON |
| `unify` | 50 % | 100 % | qwen3.6-35b-a3b think-ON |

## Cost per task

<sub>Mean per attempt: input / output tokens, then wall-clock seconds. *not reported* = no usage reported for that task; *–* = the run has no cost record for it.</sub>

| Task | inkling-2-mini think-ON | qwen3.6-35b-a3b think-ON |
|---|---|---|
| `balanced` | 106 / 308 · 7.6 s | 96 / 826 · 17.3 s |
| `bigint_div` | 169 / 5,148 · 157.9 s | 154 / 8,185 · 175.5 s |
| `cron_next` | 215 / 11,138 · 323.2 s | 187 / 11,675 · 249.2 s |
| `diff_lines` | 155 / 8,742 · 254.2 s | 137 / 8,378 · 181.0 s |
| `edit_distance` | 87 / 732 · 19.2 s | 82 / 1,454 · 30.3 s |
| `expr_eval` | 115 / 5,428 · 146.0 s | 105 / 10,333 · 218.3 s |
| `flatten_json` | 126 / 6,143 · 171.7 s | 111 / 4,633 · 99.6 s |
| `json5_parse` | 212 / 8,766 · 236.6 s | 180 / 13,662 · 284.6 s |
| `lru_cache` | 135 / 823 · 21.4 s | 126 / 10,018 · 201.7 s |
| `merge_intervals` | 101 / 546 · 13.9 s | 86 / 1,629 · 34.1 s |
| `range_module` | 150 / 6,105 · 194.0 s | 132 / 11,378 · 244.9 s |
| `rate_limiter` | 158 / 2,584 · 81.6 s | 144 / 3,384 · 75.6 s |
| `regex_match` | 129 / 2,528 · 63.3 s | 119 / 5,793 · 119.4 s |
| `retry_decorator` | 132 / 1,588 · 50.2 s | 118 / 8,850 · 184.6 s |
| `roman` | 90 / 1,060 · 39.0 s | 86 / 1,176 · 24.2 s |
| `running_median` | 170 / 13,621 · 394.7 s | 163 / 11,941 · 254.7 s |
| `sql_parse` | 150 / 6,460 · 192.8 s | 130 / 5,252 · 117.8 s |
| `sql_select` | 236 / 11,387 · 304.8 s | 211 / 14,904 · 308.8 s |
| `topo_batches` | 179 / 2,575 · 82.0 s | 156 / 5,522 · 116.7 s |
| `topo_sort` | 129 / 1,083 · 34.8 s | 121 / 3,962 · 86.0 s |
| `two_sum` | 125 / 458 · 23.1 s | 114 / 919 · 19.6 s |
| `tx_dict` | 216 / 7,896 · 245.1 s | 191 / 8,622 · 188.2 s |
| `unify` | 231 / 4,492 · 144.6 s | 200 / 11,738 · 248.6 s |
| `version_cmp` | 115 / 1,506 · 38.4 s | 105 / 1,839 · 39.0 s |
| `weighted_intervals` | 160 / 1,005 · 30.6 s | 147 / 5,004 · 106.7 s |
| `word_freq` | 134 / 480 · 14.6 s | 122 / 1,955 · 41.3 s |
| `word_ladder` | 144 / 2,193 · 75.6 s | 134 / 3,930 · 85.4 s |
| `wrap_min_raggedness` | 164 / 10,433 · 335.0 s | 151 / 10,950 · 239.1 s |

## Caveats

- 2 samples per task. Every solve rate carries a 95% Wilson interval over the generations behind it, and a margin between two runs is only a result when the 95% Newcombe interval of the difference excludes zero. The intervals treat each generation as independent; samples of one task are correlated, so with few tasks the true uncertainty is if anything wider. Raise `--samples` before calling a close race.
- Single-turn Python code generation only. Multi-turn agentic tool use is not exercised here.
- A truncated generation counts as a failure; a high `Truncated` column means runaway reasoning, which hangs real agents.

## Raw data

- `inkling-2-mini-think-on.json` — inkling-2-mini think-ON
- `qwen3.6-35b-a3b-all-on.json` — qwen3.6-35b-a3b think-ON
