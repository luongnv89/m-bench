# Qwen4-35B-A3B GGUF vs Qwen3.6-35B-A3B on DGX Spark

**Question.** Should unsloth/Qwen4-35B-A3B-GGUF replace the incumbent Qwen3.6 serving on this machine?

**Verdict.** Canary Qwen4 thinking-ON; do not use non-thinking as the default, and do not retire the incumbent vLLM service until llama.cpp master proves stable at production concurrency.

## Setup

| | |
|---|---|
| Endpoint | mixed — `http://localhost:8001` (montimage-dgx-sp OFF 1), `http://127.0.0.1:8803` (qwen4-35b-a3b-ud OFF 1), `http://localhost:8001` (montimage-dgx-sp ON 1), `http://127.0.0.1:8803` (qwen4-35b-a3b-ud ON 1), `http://localhost:8001` (montimage-dgx-sp OFF 2), `http://127.0.0.1:8803` (qwen4-35b-a3b-ud OFF 2), `http://localhost:8001` (montimage-dgx-sp ON 2), `http://127.0.0.1:8803` (qwen4-35b-a3b-ud ON 2) |
| Tasks | mixed — 28 (montimage-dgx-sp OFF 1), 28 (qwen4-35b-a3b-ud OFF 1), 28 (montimage-dgx-sp ON 1), 28 (qwen4-35b-a3b-ud ON 1), 8 (montimage-dgx-sp OFF 2), 8 (qwen4-35b-a3b-ud OFF 2), 8 (montimage-dgx-sp ON 2), 8 (qwen4-35b-a3b-ud ON 2) |
| Samples per task | 2 (⇒ mixed — 56 (montimage-dgx-sp OFF 1), 56 (qwen4-35b-a3b-ud OFF 1), 56 (montimage-dgx-sp ON 1), 56 (qwen4-35b-a3b-ud ON 1), 16 (montimage-dgx-sp OFF 2), 16 (qwen4-35b-a3b-ud OFF 2), 16 (montimage-dgx-sp ON 2), 16 (qwen4-35b-a3b-ud ON 2) generations per run) |
| Concurrency | 4 |
| Metric | pass@1 over hidden executable unit tests, with a 95% Wilson interval |

## Headline

| Run | pass@1 (95% CI) | Tokens per task | Time per task |
|---|---|---|---|---|
| incumbent-qwen3.6-think-off | 69.6 % (57–80) | 138 in / 889 out | 21.1 s |
| qwen4-udq4kxl-think-off | 73.2 % (60–83) | 149 in / 516 out | 13.9 s |
| incumbent-qwen3.6-think-on | 76.8 % (64–86) | 136 in / 7,126 out | 153.0 s |
| qwen4-udq4kxl-think-on | 89.3 % (79–95) | 148 in / 3,437 out | 88.4 s |
| incumbent-qwen3.6-agentic-off | 93.8 % (72–99) | 22,296 in / 1,352 out | 42.0 s |
| qwen4-udq4kxl-agentic-off | 93.8 % (72–99) | 37,377 in / 1,898 out | 74.9 s |
| incumbent-qwen3.6-agentic-on | 100.0 % (81–100) | 9,926 in / 1,518 out | 39.6 s |
| qwen4-udq4kxl-agentic-on | 100.0 % (81–100) | 15,761 in / 1,704 out | 57.3 s |

<sub>The bracket is the 95% Wilson interval of the solve rate, in points. *Tokens* and *time* are the mean per task attempt (input and output tokens as the endpoint or harness reported them; wall-clock seconds).</sub>

## At a glance

| # | Run | Harness · thinking | pass@1 | Tokens / task | Time / task |
|---|---|---|---|---|---|
| 1 | incumbent-qwen3.6-agentic-off | built-in loop · OFF | `█████████▍` 94 % <sub>(72–99)</sub> | `██████░░░░` 24k | `██▊░░░░░░░` 42 s |
| 2 | qwen4-udq4kxl-agentic-off | built-in loop · OFF | `█████████▍` 94 % <sub>(72–99)</sub> | `██████████` 39k | `████▉░░░░░` 75 s |
| 3 | qwen4-udq4kxl-think-off | built-in loop · OFF | `███████▍░░` 73 % <sub>(60–83)</sub> | `▏░░░░░░░░░` 665 | `▉░░░░░░░░░` 14 s |
| 4 | incumbent-qwen3.6-think-off | built-in loop · OFF | `███████░░░` 70 % <sub>(57–80)</sub> | `▎░░░░░░░░░` 1.0k | `█▍░░░░░░░░` 21 s |
| 5 | incumbent-qwen3.6-agentic-on | built-in loop · ON | `██████████` 100 % <sub>(81–100)</sub> | `██▉░░░░░░░` 11k | `██▋░░░░░░░` 40 s |
| 6 | qwen4-udq4kxl-agentic-on | built-in loop · ON | `██████████` 100 % <sub>(81–100)</sub> | `████▌░░░░░` 17k | `███▊░░░░░░` 57 s |
| 7 | qwen4-udq4kxl-think-on | built-in loop · ON | `████████▉░` 89 % <sub>(79–95)</sub> | `▉░░░░░░░░░` 3.6k | `█████▊░░░░` 88 s |
| 8 | incumbent-qwen3.6-think-on | built-in loop · ON | `███████▋░░` 77 % <sub>(64–86)</sub> | `█▉░░░░░░░░` 7.3k | `██████████` 153 s |

<sub>Solve-rate bars run 0–100 %, bracket = 95% interval. Token and time bars are scaled to the costliest row — shorter is cheaper. Rows are sorted only **within** one harness and thinking mode; bars from different groups are side by side, not ranked.</sub>

```mermaid
quadrantChart
    title pass@1 vs tokens per task
    x-axis Cheaper --> Costlier - max 39k tok
    y-axis Lower pass@1 --> Higher pass@1
    1: [0.60, 0.94]
    2: [0.96, 0.94]
    3: [0.04, 0.73]
    4: [0.04, 0.70]
    5: [0.29, 0.96]
    6: [0.44, 0.96]
    7: [0.09, 0.89]
    8: [0.18, 0.77]
```

```mermaid
quadrantChart
    title pass@1 vs time per task
    x-axis Cheaper --> Costlier - max 153 s
    y-axis Lower pass@1 --> Higher pass@1
    1: [0.27, 0.94]
    2: [0.49, 0.94]
    3: [0.09, 0.73]
    4: [0.14, 0.70]
    5: [0.26, 0.96]
    6: [0.37, 0.96]
    7: [0.58, 0.89]
    8: [0.96, 0.77]
```

<sub>Points are the `#` column above. Up is better, left is cheaper: the top-left corner is the most solved for the least spent. Cost is scaled to the costliest run.</sub>

## Results

| Run | pass@1 | easy | medium | hard | Wall | Mean out tok | Truncated | tok/s |
|---|---|---|---|---|---|---|---|---|
| incumbent-qwen3.6-think-off | 69.6 % | 100.0 % | 81.2 % | 56.2 % | 332 s | 889 | 0 | 40.7 |
| qwen4-udq4kxl-think-off | 73.2 % | 100.0 % | 93.8 % | 56.2 % | 208 s | 516 | 0 | 34.7 |
| incumbent-qwen3.6-think-on | 76.8 % | 100.0 % | 87.5 % | 65.6 % | 2,215 s | 7,126 | 6 | 46.7 |
| qwen4-udq4kxl-think-on | 89.3 % | 100.0 % | 93.8 % | 84.4 % | 1,326 s | 3,437 | 1 | 39.1 |
| incumbent-qwen3.6-agentic-off | 93.8 % | — | — | 93.8 % | 179 s | 1,352 | 0 | 33.2 |
| qwen4-udq4kxl-agentic-off | 93.8 % | — | — | 93.8 % | 313 s | 1,898 | 0 | 25.0 |
| **incumbent-qwen3.6-agentic-on** | **100.0 %** | — | — | 100.0 % | 179 s | 1,518 | 0 | 38.1 |
| qwen4-udq4kxl-agentic-on | 100.0 % | — | — | 100.0 % | 241 s | 1,704 | 0 | 29.7 |

<sub>Bars below are numbered as in the `#` column of *At a glance*.</sub>

```mermaid
xychart-beta
    title "pass@1 (%)"
    x-axis ["#4", "#3", "#8", "#7", "#1", "#2", "#5", "#6"]
    y-axis "pass@1 %" 0 --> 100
    bar [69.64, 73.21, 76.79, 89.29, 93.75, 93.75, 100, 100]
```

```mermaid
xychart-beta
    title "Cost of that accuracy — suite wall-clock (s)"
    x-axis ["#4", "#3", "#8", "#7", "#1", "#2", "#5", "#6"]
    y-axis "seconds" 0 --> 2547
    bar [331.9, 207.7, 2215, 1326, 179, 312.9, 178.9, 240.8]
```

```mermaid
xychart-beta
    title "Cost of that accuracy — tokens per task (in + out)"
    x-axis ["#4", "#3", "#8", "#7", "#1", "#2", "#5", "#6"]
    y-axis "tokens" 0 --> 4.517e+04
    bar [1027, 665, 7262, 3585, 2.365e+04, 3.927e+04, 1.144e+04, 1.746e+04]
```

```mermaid
xychart-beta
    title "Mean output tokens per answer"
    x-axis ["#4", "#3", "#8", "#7", "#1", "#2", "#5", "#6"]
    y-axis "tokens" 0 --> 8195
    bar [889, 516, 7126, 3437, 1352, 1898, 1518, 1704]
```

## By difficulty

| Run | easy | medium | hard |
|---|---|---|---|
| incumbent-qwen3.6-think-off | `████████` 100 % | `██████▌░` 81 % | `████▌░░░` 56 % |
| qwen4-udq4kxl-think-off | `████████` 100 % | `███████▌` 94 % | `████▌░░░` 56 % |
| incumbent-qwen3.6-think-on | `████████` 100 % | `███████░` 88 % | `█████▎░░` 66 % |
| qwen4-udq4kxl-think-on | `████████` 100 % | `███████▌` 94 % | `██████▊░` 84 % |
| incumbent-qwen3.6-agentic-off | — | — | `███████▌` 94 % |
| qwen4-udq4kxl-agentic-off | — | — | `███████▌` 94 % |
| incumbent-qwen3.6-agentic-on | — | — | `████████` 100 % |
| qwen4-udq4kxl-agentic-on | — | — | `████████` 100 % |

## Task by task

<sub>Per-task solve rate (%). Tasks the runs disagree on are listed first, widest gap on top.</sub>

| Task | montimage-dgx-sp OFF 1 | qwen4-35b-a3b-ud OFF 1 | montimage-dgx-sp ON 1 | qwen4-35b-a3b-ud ON 1 | montimage-dgx-sp OFF 2 | qwen4-35b-a3b-ud OFF 2 | montimage-dgx-sp ON 2 | qwen4-35b-a3b-ud ON 2 |
|---|---|---|---|---|---|---|---|---|
| `diff_lines` | 🟥 0 | 🟩 100 | 🟩 100 | 🟩 100 | – | – | – | – |
| `json5_parse` | 🟨 50 | 🟥 0 | 🟨 50 | 🟩 100 | – | – | – | – |
| `range_module` | 🟥 0 | 🟥 0 | 🟩 100 | 🟩 100 | – | – | – | – |
| `tx_dict` | 🟥 0 | 🟥 0 | 🟥 0 | 🟩 100 | – | – | – | – |
| `bigint_div` | 🟩 100 | 🟨 50 | 🟨 50 | 🟩 100 | – | – | – | – |
| `cron_next` | 🟥 0 | 🟨 50 | 🟥 0 | 🟥 0 | – | – | – | – |
| `expr_eval` | 🟨 50 | 🟩 100 | 🟩 100 | 🟩 100 | – | – | – | – |
| `hidden_spec_compliance` | – | – | – | – | 🟨 50 | 🟩 100 | 🟩 100 | 🟩 100 |
| `lru_cache` | 🟩 100 | 🟩 100 | 🟨 50 | 🟩 100 | – | – | – | – |
| `rate_limiter` | 🟩 100 | 🟩 100 | 🟩 100 | 🟨 50 | – | – | – | – |
| `running_median` | 🟥 0 | 🟨 50 | 🟨 50 | 🟨 50 | – | – | – | – |
| `sql_parse` | 🟨 50 | 🟩 100 | 🟩 100 | 🟩 100 | – | – | – | – |
| `sql_select` | 🟥 0 | 🟥 0 | 🟥 0 | 🟨 50 | – | – | – | – |
| `unify` | 🟨 50 | 🟥 0 | 🟥 0 | 🟨 50 | – | – | – | – |
| `weighted_intervals` | 🟩 100 | 🟨 50 | 🟩 100 | 🟩 100 | – | – | – | – |
| `word_ladder` | 🟩 100 | 🟩 100 | 🟨 50 | 🟩 100 | – | – | – | – |
| `wrap_min_raggedness` | 🟨 50 | 🟨 50 | 🟩 100 | 🟩 100 | – | – | – | – |
| `wrong_test_not_code` | – | – | – | – | 🟩 100 | 🟨 50 | 🟩 100 | 🟩 100 |
| `api_migration` | – | – | – | – | 🟩 100 | 🟩 100 | 🟩 100 | 🟩 100 |
| `balanced` | 🟩 100 | 🟩 100 | 🟩 100 | 🟩 100 | – | – | – | – |
| `cascading_failures` | – | – | – | – | 🟩 100 | 🟩 100 | 🟩 100 | 🟩 100 |
| `conflicting_docs` | – | – | – | – | 🟩 100 | 🟩 100 | 🟩 100 | 🟩 100 |
| `decoy_bug` | – | – | – | – | 🟩 100 | 🟩 100 | 🟩 100 | 🟩 100 |
| `edit_distance` | 🟩 100 | 🟩 100 | 🟩 100 | 🟩 100 | – | – | – | – |
| `flatten_json` | 🟩 100 | 🟩 100 | 🟩 100 | 🟩 100 | – | – | – | – |
| `generalise_migration` | – | – | – | – | 🟩 100 | 🟩 100 | 🟩 100 | 🟩 100 |
| `merge_intervals` | 🟩 100 | 🟩 100 | 🟩 100 | 🟩 100 | – | – | – | – |
| `perf_budget` | – | – | – | – | 🟩 100 | 🟩 100 | 🟩 100 | 🟩 100 |
| `regex_match` | 🟩 100 | 🟩 100 | 🟩 100 | 🟩 100 | – | – | – | – |
| `retry_decorator` | 🟩 100 | 🟩 100 | 🟩 100 | 🟩 100 | – | – | – | – |
| `roman` | 🟩 100 | 🟩 100 | 🟩 100 | 🟩 100 | – | – | – | – |
| `topo_batches` | 🟩 100 | 🟩 100 | 🟩 100 | 🟩 100 | – | – | – | – |
| `topo_sort` | 🟩 100 | 🟩 100 | 🟩 100 | 🟩 100 | – | – | – | – |
| `two_sum` | 🟩 100 | 🟩 100 | 🟩 100 | 🟩 100 | – | – | – | – |
| `version_cmp` | 🟩 100 | 🟩 100 | 🟩 100 | 🟩 100 | – | – | – | – |
| `word_freq` | 🟩 100 | 🟩 100 | 🟩 100 | 🟩 100 | – | – | – | – |

## Cost per task

<sub>Mean per attempt: input / output tokens, then wall-clock seconds. *not reported* = no usage reported for that task; *–* = the run has no cost record for it.</sub>

| Task | incumbent-qwen3.6-think-off | qwen4-udq4kxl-think-off | incumbent-qwen3.6-think-on | qwen4-udq4kxl-think-on | incumbent-qwen3.6-agentic-off | qwen4-udq4kxl-agentic-off | incumbent-qwen3.6-agentic-on | qwen4-udq4kxl-agentic-on |
|---|---|---|---|---|---|---|---|---|
| `api_migration` | – | – | – | – | 22,497 / 1,182 · 33.7 s | 18,608 / 1,041 · 42.3 s | 9,396 / 1,132 · 29.1 s | 24,096 / 1,370 · 47.4 s |
| `balanced` | 98 / 216 · 7.5 s | 109 / 94 · 3.0 s | 96 / 1,122 · 25.3 s | 108 / 224 · 6.3 s | – | – | – | – |
| `bigint_div` | 156 / 1,550 · 35.4 s | 167 / 714 · 20.0 s | 154 / 8,004 · 169.2 s | 166 / 6,296 · 166.8 s | – | – | – | – |
| `cascading_failures` | – | – | – | – | 10,599 / 879 · 23.9 s | 9,985 / 781 · 32.8 s | 7,718 / 1,119 · 29.0 s | 6,888 / 656 · 25.4 s |
| `conflicting_docs` | – | – | – | – | 13,004 / 795 · 27.5 s | 34,154 / 2,307 · 82.4 s | 10,847 / 1,289 · 36.0 s | 13,000 / 1,650 · 51.3 s |
| `cron_next` | 189 / 1,524 · 33.6 s | 200 / 852 · 23.5 s | 187 / 11,303 · 242.0 s | 199 / 4,725 · 127.0 s | – | – | – | – |
| `decoy_bug` | – | – | – | – | 7,560 / 496 · 15.4 s | 10,834 / 450 · 21.8 s | 7,443 / 869 · 23.7 s | 6,004 / 467 · 15.3 s |
| `diff_lines` | 139 / 533 · 11.7 s | 150 / 344 · 8.8 s | 137 / 5,058 · 105.6 s | 149 / 4,358 · 113.8 s | – | – | – | – |
| `edit_distance` | 84 / 365 · 9.3 s | 95 / 153 · 4.5 s | 82 / 2,214 · 46.2 s | 94 / 294 · 7.4 s | – | – | – | – |
| `expr_eval` | 107 / 1,218 · 27.1 s | 118 / 844 · 22.7 s | 105 / 8,009 · 167.5 s | 117 / 2,856 · 70.2 s | – | – | – | – |
| `flatten_json` | 113 / 398 · 9.9 s | 124 / 284 · 9.0 s | 111 / 4,496 · 95.6 s | 123 / 2,528 · 67.2 s | – | – | – | – |
| `generalise_migration` | – | – | – | – | 19,465 / 1,082 · 34.4 s | 60,059 / 2,778 · 94.7 s | 12,844 / 1,014 · 29.3 s | 9,864 / 806 · 27.6 s |
| `hidden_spec_compliance` | – | – | – | – | 42,488 / 2,449 · 68.0 s | 9,444 / 1,016 · 41.4 s | 6,102 / 2,716 · 69.3 s | 28,400 / 3,296 · 111.4 s |
| `json5_parse` | 182 / 2,760 · 64.9 s | 193 / 1,736 · 45.2 s | 180 / 15,230 · 319.8 s | 192 / 5,129 · 122.3 s | – | – | – | – |
| `lru_cache` | 128 / 476 · 12.1 s | 139 / 200 · 5.4 s | 126 / 10,066 · 206.7 s | 138 / 684 · 16.4 s | – | – | – | – |
| `merge_intervals` | 88 / 158 · 4.2 s | 99 / 114 · 3.1 s | 86 / 5,530 · 118.0 s | 98 / 264 · 6.3 s | – | – | – | – |
| `perf_budget` | – | – | – | – | 37,208 / 2,693 · 100.2 s | 104,254 / 5,624 · 238.0 s | 12,525 / 2,134 · 60.5 s | 24,058 / 4,260 · 146.9 s |
| `range_module` | 134 / 1,466 · 34.0 s | 145 / 616 · 17.4 s | 132 / 10,582 · 224.7 s | 144 / 10,338 · 271.8 s | – | – | – | – |
| `rate_limiter` | 146 / 194 · 4.6 s | 157 / 160 · 4.5 s | 144 / 6,676 · 145.9 s | 156 / 1,314 · 34.8 s | – | – | – | – |
| `regex_match` | 121 / 463 · 11.6 s | 132 / 321 · 9.0 s | 119 / 4,484 · 92.9 s | 131 / 840 · 21.8 s | – | – | – | – |
| `retry_decorator` | 120 / 110 · 2.5 s | 131 / 111 · 3.7 s | 118 / 2,636 · 58.4 s | 130 / 507 · 12.4 s | – | – | – | – |
| `roman` | 88 / 189 · 7.1 s | 99 / 164 · 5.6 s | 86 / 1,424 · 29.7 s | 98 / 260 · 6.4 s | – | – | – | – |
| `running_median` | 165 / 2,138 · 46.4 s | 176 / 1,318 · 32.0 s | 163 / 9,842 · 183.2 s | 175 / 15,948 · 394.3 s | – | – | – | – |
| `sql_parse` | 132 / 620 · 14.7 s | 143 / 199 · 6.2 s | 130 / 5,444 · 119.1 s | 142 / 2,608 · 64.7 s | – | – | – | – |
| `sql_select` | 213 / 3,468 · 78.5 s | 224 / 2,588 · 60.4 s | 211 / 16,000 · 384.4 s | 223 / 14,396 · 365.1 s | – | – | – | – |
| `topo_batches` | 158 / 460 · 11.4 s | 169 / 345 · 9.4 s | 156 / 8,174 · 176.3 s | 168 / 1,708 · 43.7 s | – | – | – | – |
| `topo_sort` | 123 / 310 · 6.7 s | 134 / 194 · 5.3 s | 121 / 3,981 · 83.3 s | 133 / 908 · 23.0 s | – | – | – | – |
| `two_sum` | 116 / 70 · 2.0 s | 127 / 73 · 3.3 s | 114 / 951 · 20.6 s | 126 / 90 · 2.7 s | – | – | – | – |
| `tx_dict` | 193 / 1,867 · 46.8 s | 204 / 894 · 25.2 s | 191 / 16,000 · 368.2 s | 203 / 5,718 · 154.3 s | – | – | – | – |
| `unify` | 202 / 968 · 22.1 s | 213 / 550 · 15.2 s | 200 / 10,117 · 216.9 s | 212 / 5,480 · 145.1 s | – | – | – | – |
| `version_cmp` | 107 / 180 · 4.2 s | 118 / 152 · 4.3 s | 105 / 3,213 · 69.7 s | 117 / 478 · 10.8 s | – | – | – | – |
| `weighted_intervals` | 149 / 528 · 14.4 s | 160 / 364 · 10.7 s | 147 / 5,174 · 109.6 s | 159 / 645 · 16.7 s | – | – | – | – |
| `word_freq` | 124 / 140 · 3.7 s | 135 / 91 · 2.9 s | 122 / 1,925 · 44.7 s | 134 / 353 · 9.0 s | – | – | – | – |
| `word_ladder` | 136 / 223 · 5.3 s | 147 / 171 · 5.3 s | 134 / 9,810 · 200.1 s | 146 / 1,076 · 27.2 s | – | – | – | – |
| `wrap_min_raggedness` | 153 / 2,300 · 58.2 s | 164 / 802 · 23.7 s | 151 / 12,071 · 260.4 s | 163 / 6,221 · 167.7 s | – | – | – | – |
| `wrong_test_not_code` | – | – | – | – | 25,544 / 1,238 · 33.1 s | 51,675 / 1,187 · 45.8 s | 12,530 / 1,872 · 40.2 s | 13,776 / 1,130 · 32.9 s |

## Reading the numbers

## Decision

**Best measured candidate mode: thinking ON.** It is the only Qwen4 mode with a clear capability signal: 89.3 % pass@1 on `all`, versus 76.8 % for the incumbent Qwen3.6 thinking-ON endpoint. It also cuts mean output tokens from 7,126 to 3,437 and suite wall-clock from 2,215 s to 1,326 s.

**Do not treat this as a blind production replacement yet.** The one-shot margin is large but not statistically decisive at two samples per task, and the candidate was measured through a freshly built llama.cpp master rather than the current tuned vLLM service. Nevertheless, the pi coding-agent cross-check removes the main agentic concern: Qwen4 matched the incumbent's 100 % solve rate there while using fewer tool calls. The right next step is a canary of Qwen4 thinking-ON as an alternate endpoint, with the incumbent vLLM service kept available as rollback until llama.cpp master passes a concurrency and stability soak test.

## Measured comparison

### One-shot coding (`all`, 28 tasks x 2 samples)

| Run | pass@1 | hard tier | output tok/task | wall | truncated |
|---|---:|---:|---:|---:|---:|
| Qwen3.6/vLLM, thinking OFF | 69.6 % | 56.2 % | 889 | 332 s | 0 |
| Qwen3.6/vLLM, thinking ON | 76.8 % | 65.6 % | 7,126 | 2,215 s | 6 |
| Qwen4/llama.cpp, thinking OFF | 73.2 % | 56.2 % | 516 | 208 s | 0 |
| **Qwen4/llama.cpp, thinking ON** | **89.3 %** | **84.4 %** | **3,437** | **1,326 s** | **1** |

The Qwen4 thinking-ON improvement is concentrated in the hard tier: `bigint_div`, `json5_parse`, `lru_cache`, `sql_select`, `tx_dict`, `unify`, and `word_ladder` improve; `rate_limiter` is the only regression among differing tasks. `cron_next` fails in both models and both modes.

Thinking is not optional for hard one-shot Qwen4 use. Qwen4 loses 16.1 points overall and 28.1 hard-tier points when thinking is disabled. In exchange, non-thinking is 6.7x cheaper in output tokens and 6.4x faster in suite wall-clock. It is a good cheap mode for easy/medium work, not the correctness mode.

### Agentic tool loop (`agentic-hard`, 8 tasks x 2 samples)

| Run | solve | agent score | calls vs par | turns | input tok/task | output tok/task | wall |
|---|---:|---:|---:|---:|---:|---:|---:|
| Qwen3.6/vLLM, thinking OFF | 93.8 % | 45.9 | 13.4 vs 5.9 | 9.8 | 22,296 | 1,352 | 179 s |
| Qwen3.6/vLLM, thinking ON | **100.0 %** | **58.3** | **10.7 vs 5.9** | **6.4** | **9,926** | **1,518** | **179 s** |
| Qwen4/llama.cpp, thinking OFF | 93.8 % | 39.2 | 16.9 vs 5.9 | 13.4 | 37,377 | 1,898 | 313 s |
| Qwen4/llama.cpp, thinking ON | **100.0 %** | 55.0 | 12.4 vs 5.9 | 8.9 | 15,761 | 1,704 | 241 s |

Qwen4 thinking-ON solves everything the incumbent solves, but it does not win the tool-loop efficiency measurement: it uses more calls, more turns, more input tokens, and more wall-clock than Qwen3.6 thinking-ON. The difference in agent score is small (55.0 vs 58.3), but the input-token difference is large enough to matter. Tool-call compatibility itself works: no malformed arguments and no unknown tools in either Qwen4 thinking run.

Qwen4 thinking-OFF is clearly the wrong agentic mode here. It often reaches correct final workspaces, but only after long loops: 16.9 mean calls versus par 5.9, two turn-limit hits, one no-tool-call stall, and 37k mean input tokens per task.

### pi coding-agent cross-check (`agentic-hard`, 8 tasks x 2 samples)

The built-in loop is not the coding agent used on this machine, so both thinking-ON endpoints were also measured through pi 1.6.1 in isolated mode. The result reverses the built-in efficiency concern:

| pi run | solve | agent score | calls vs par | turns | valid calls | output tok/task | wall |
|---|---:|---:|---:|---:|---:|---:|---:|
| Qwen3.6/vLLM, thinking ON | **100.0 %** | 74.2 | 8.2 vs 5.9 | 5.5 | **97.7 %** | **1,566** | **216 s** |
| **Qwen4/llama.cpp, thinking ON** | **100.0 %** | **83.7** | **6.4 vs 5.9** | 5.7 | 90.3 % | 1,861 | 299 s |

Qwen4's paired efficiency advantage is +9.4 points: 9 wins, 3 ties, 4 losses across matched samples. It solves everything with fewer calls, but emits more output tokens, has more failed tool calls, and is slower through llama.cpp than the incumbent is through vLLM. Do not compare the pi input-token columns across these endpoints: vLLM and llama.cpp report prompt/prefix-cache usage differently. Both pi runs warned that Linux subprocesses were unsandboxed and hidden tests were not tamper-proof. Details are in [REPORT-harness-pi.md](REPORT-harness-pi.md).

## Statistical caution

At two samples per task, the independent Newcombe 95 % interval for the one-shot thinking-ON margin (+12.5 points) is approximately **-7.4 to +30.8 points**, so the solve-rate margin is not statistically decisive under the repository rule. The same caution applies even more strongly to the smaller non-thinking and agentic differences.

What is not noise is the cost pattern: Qwen4 thinking-ON consistently used about half the incumbent's output tokens, had one truncation instead of six, and its hard-tier wins were broad rather than confined to a single task. Treat solve rate as a strong directional result that needs more samples for proof, not as a fully established 12.5-point advantage.

## Serving configuration measured

The candidate was `unsloth/Qwen4-35B-A3B-GGUF`, quant `UD-Q4_K_XL` (33.74 GiB in two GGUF shards), served by llama.cpp `1.1.0-dev` commit `72a780e`, built locally with CUDA 13.0 on this GB10 machine. The exact launch script is saved beside this report as `start-qwen4-llamacpp.sh`.

Important serving facts:

- The GGUF contains 20.44 GiB of routed-expert tensors and a separate 10.73 GiB per-layer n-gram embedding tensor. The latter was kept lazy/on CPU with `-ot per_layer_token_embd=CPU --lazy-mode on`; all ordinary expert weights were placed on the GPU with `--n-gpu-layers all`.
- An initial CPU-expert/MoE-cache attempt was not viable for this benchmark: only about 5-6 tokens/s per slot. With the non-engram weights fully GPU-resident, generation was typically 35-45 tokens/s per slot during the benchmark.
- Embedded MTP speculative decoding was enabled with `--spec-type draft-mtp --spec-draft-n-max 2`. Server logs show weighted draft acceptance of about 59.9 % in thinking mode and 73.1 % in non-thinking mode (mean accepted length about 2.29/2.44).
- At 131k context and four auto slots, the llama.cpp process used about **28.6 GiB** of GPU memory. The incumbent vLLM process used about **73.3 GiB** at its 262k/twelve-sequence configuration. These are not identical concurrency configurations, but Qwen4 is plainly much lighter.
- Both models were co-resident during measurement because the shared vLLM endpoint was never restarted. This left little free system memory and may have penalized Qwen4 wall-clock slightly. In a real replacement the 73.3 GiB vLLM allocation would be released.
- Startup takes roughly 90-105 seconds with the full non-engram model on GPU. Only four parallel slots were measured; higher-concurrency behavior is unknown and is a real operational caveat compared with the incumbent's `--max-num-seqs 12` vLLM service.

## Bottom line

Qwen4 thinking-ON is a credible successor for this machine's local coding workload: better directional one-shot correctness, much lower reasoning cost, fewer runaway truncations, a much smaller memory footprint, and a successful pi coding-agent cross-check with fewer tool calls than the incumbent. The evidence is still noisy and the serving stack is the main risk. Canary it with thinking ON; do not make non-thinking the default, and do not retire the vLLM service until llama.cpp master has proven stable at the concurrency this machine actually serves.

## Caveats

- 2 samples per task. Every solve rate carries a 95% Wilson interval over the generations behind it, and a margin between two runs is only a result when the 95% Newcombe interval of the difference excludes zero. The intervals treat each generation as independent; samples of one task are correlated, so with few tasks the true uncertainty is if anything wider. Raise `--samples` before calling a close race.
- The one-shot suites are single-turn Python generation; `agentic-hard` uses benchkit's built-in multi-turn tool loop, not a real coding-agent harness unless explicitly labelled as one.
- The pi cross-check is labelled separately. On this Linux machine pi subprocesses were not sandboxed, so those perfect solve rates are comparative evidence, not tamper-proof measurements.
- A truncated generation counts as a failure; a high `Truncated` column means runaway reasoning, which hangs real agents.

## Raw data

- `incumbent-qwen3.6-think-off.json` — incumbent-qwen3.6-think-off
- `qwen4-udq4kxl-think-off.json` — qwen4-udq4kxl-think-off
- `incumbent-qwen3.6-think-on.json` — incumbent-qwen3.6-think-on
- `qwen4-udq4kxl-think-on.json` — qwen4-udq4kxl-think-on
- `incumbent-qwen3.6-agentic-off.json` — incumbent-qwen3.6-agentic-off
- `qwen4-udq4kxl-agentic-off.json` — qwen4-udq4kxl-agentic-off
- `incumbent-qwen3.6-agentic-on.json` — incumbent-qwen3.6-agentic-on
- `qwen4-udq4kxl-agentic-on.json` — qwen4-udq4kxl-agentic-on
- `incumbent-qwen3.6-pi-agentic-on.json` — incumbent-qwen3.6-pi-think-on
- `qwen4-udq4kxl-pi-agentic-on.json` — qwen4-udq4kxl-pi-think-on
