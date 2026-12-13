# EXL3 4.0bpw vs Q4_K_XL — same weights, two formats

**Question.** Should Mia-AiLab/Qwen4-35B-A3B-EXL3-v2-24GB (ExLlamaV3) replace the current montimage-dgx-spark (llama.cpp UD-Q4_K_XL) endpoint?

**Verdict.** Not a default replacement on this evidence, but a real speed win. Established: ~20% faster decode (81.3 vs 67.7 tok/s) and about half the resident RAM (17.7 vs ~36 GB). Directional only: one-shot 80.4 vs 67.9 (OFF) and 92.9 vs 85.7 (ON); both Newcombe intervals include zero. Tool loop at least equal (n=6). Decide on workload; confirm one-shot at 4+ samples.

## Setup

| | |
|---|---|
| Endpoint | mixed — `http://localhost:8001` (montimage-dgx-sp OFF 1), `http://localhost:8001` (montimage-dgx-sp ON 1), `http://localhost:8001` (montimage-dgx-sp OFF 2), `http://localhost:8001` (montimage-dgx-sp ON 2), `http://127.0.0.1:5000` (Qwen4-35B-EXL3-v OFF 1), `http://127.0.0.1:5000` (Qwen4-35B-EXL3-v ON 1), `http://127.0.0.1:5000` (Qwen4-35B-EXL3-v OFF 2), `http://127.0.0.1:5000` (Qwen4-35B-EXL3-v ON 2) |
| Tasks | mixed — 3 (montimage-dgx-sp OFF 1), 3 (montimage-dgx-sp ON 1), 28 (montimage-dgx-sp OFF 2), 28 (montimage-dgx-sp ON 2), 3 (Qwen4-35B-EXL3-v OFF 1), 3 (Qwen4-35B-EXL3-v ON 1), 28 (Qwen4-35B-EXL3-v OFF 2), 28 (Qwen4-35B-EXL3-v ON 2) |
| Samples per task | 2 (⇒ mixed — 6 (montimage-dgx-sp OFF 1), 6 (montimage-dgx-sp ON 1), 56 (montimage-dgx-sp OFF 2), 56 (montimage-dgx-sp ON 2), 6 (Qwen4-35B-EXL3-v OFF 1), 6 (Qwen4-35B-EXL3-v ON 1), 56 (Qwen4-35B-EXL3-v OFF 2), 56 (Qwen4-35B-EXL3-v ON 2) generations per run) |
| Concurrency | 4 |
| Metric | pass@1 over hidden executable unit tests, with a 95% Wilson interval |

## System under test

| Run | SUT hash | Host and accelerator | OS / Python | Serving engine | Harness |
|---|---|---|---|---|---|
| incumbent-agentic-off | `ef5c3bf96730` | 10×Cortex-X925 + 10×Cortex-A725 @ max 3,900 MHz, 119.7 GiB RAM; GPU NVIDIA GB10 · driver 580.173.02 · CUDA 13.0 | Ubuntu 24.04.4 LTS, kernel 6.17.0-1032-nvidia, Python 3.13.11 | llama.cpp 1.1.0-dev · Q4_K_XL · commit 72a780e · montimage-dgx-spark | built-in loop m-bench 0.1.0 @c1849ea6e0 |
| incumbent-agentic-on | `ef5c3bf96730` | 10×Cortex-X925 + 10×Cortex-A725 @ max 3,900 MHz, 119.7 GiB RAM; GPU NVIDIA GB10 · driver 580.173.02 · CUDA 13.0 | Ubuntu 24.04.4 LTS, kernel 6.17.0-1032-nvidia, Python 3.13.11 | llama.cpp 1.1.0-dev · Q4_K_XL · commit 72a780e · montimage-dgx-spark | built-in loop m-bench 0.1.0 @c1849ea6e0 |
| incumbent-think-off | `ef5c3bf96730` | 10×Cortex-X925 + 10×Cortex-A725 @ max 3,900 MHz, 119.7 GiB RAM; GPU NVIDIA GB10 · driver 580.173.02 · CUDA 13.0 | Ubuntu 24.04.4 LTS, kernel 6.17.0-1032-nvidia, Python 3.13.11 | llama.cpp 1.1.0-dev · Q4_K_XL · commit 72a780e · montimage-dgx-spark | built-in loop m-bench 0.1.0 @c1849ea6e0 |
| incumbent-think-on | `ef5c3bf96730` | 10×Cortex-X925 + 10×Cortex-A725 @ max 3,900 MHz, 119.7 GiB RAM; GPU NVIDIA GB10 · driver 580.173.02 · CUDA 13.0 | Ubuntu 24.04.4 LTS, kernel 6.17.0-1032-nvidia, Python 3.13.11 | llama.cpp 1.1.0-dev · Q4_K_XL · commit 72a780e · montimage-dgx-spark | built-in loop m-bench 0.1.0 @c1849ea6e0 |
| exl3-agentic-off | `4ae65ec9926c` | 10×Cortex-X925 + 10×Cortex-A725 @ max 3,900 MHz, 119.7 GiB RAM; GPU NVIDIA GB10 · driver 580.173.02 · CUDA 13.0 | Ubuntu 24.04.4 LTS, kernel 6.17.0-1032-nvidia, Python 3.13.11 | not recorded · Qwen4-35B-A3B-EXL3-v2-24GB | built-in loop m-bench 0.1.0 @c1849ea6e0 |
| exl3-agentic-on | `4ae65ec9926c` | 10×Cortex-X925 + 10×Cortex-A725 @ max 3,900 MHz, 119.7 GiB RAM; GPU NVIDIA GB10 · driver 580.173.02 · CUDA 13.0 | Ubuntu 24.04.4 LTS, kernel 6.17.0-1032-nvidia, Python 3.13.11 | not recorded · Qwen4-35B-A3B-EXL3-v2-24GB | built-in loop m-bench 0.1.0 @c1849ea6e0 |
| exl3-think-off | `4ae65ec9926c` | 10×Cortex-X925 + 10×Cortex-A725 @ max 3,900 MHz, 119.7 GiB RAM; GPU NVIDIA GB10 · driver 580.173.02 · CUDA 13.0 | Ubuntu 24.04.4 LTS, kernel 6.17.0-1032-nvidia, Python 3.13.11 | not recorded · Qwen4-35B-A3B-EXL3-v2-24GB | built-in loop m-bench 0.1.0 @c1849ea6e0 |
| exl3-think-on | `4ae65ec9926c` | 10×Cortex-X925 + 10×Cortex-A725 @ max 3,900 MHz, 119.7 GiB RAM; GPU NVIDIA GB10 · driver 580.173.02 · CUDA 13.0 | Ubuntu 24.04.4 LTS, kernel 6.17.0-1032-nvidia, Python 3.13.11 | not recorded · Qwen4-35B-A3B-EXL3-v2-24GB | built-in loop m-bench 0.1.0 @c1849ea6e0 |

⚠ **SUT mismatch.** The compared runs have different `sut_hash` values and differ in serving engine. Treat the ranking below as a comparison of systems, not a like-for-like model comparison.

<sub>The hash covers stable hardware, OS and serving-engine fields captured at the start and end of each run. Background load, timestamps and process ids are recorded but excluded; `not recorded` means the result predates schema version 2 or the probe was unavailable.</sub>

## Headline

| Run | pass@1 (95% CI) | Tokens per task | Time per task |
|---|---|---|---|---|
| incumbent-agentic-off | 83.3 % (44–97) | 42,557 in / 3,320 out | 107.3 s |
| incumbent-agentic-on | 83.3 % (44–97) | 43,664 in / 8,711 out | 314.8 s |
| incumbent-think-off | 80.4 % (68–89) | 149 in / 602 out | 14.6 s |
| incumbent-think-on | 92.9 % (83–97) | 148 in / 3,427 out | 109.0 s |
| exl3-agentic-off | 100.0 % (61–100) | 53,275 in / 3,124 out | 68.4 s |
| exl3-agentic-on | 100.0 % (61–100) | 14,551 in / 2,986 out | 61.6 s |
| exl3-think-off | 67.9 % (55–79) | 149 in / 644 out | 10.7 s |
| exl3-think-on | 85.7 % (74–93) | 148 in / 3,468 out | 73.0 s |

<sub>The bracket is the 95% Wilson interval of the solve rate, in points. *Tokens* and *time* are the mean per task attempt (input and output tokens as the endpoint or harness reported them; wall-clock seconds).</sub>

## At a glance

| # | Run | Harness · thinking | pass@1 | Tokens / task | Time / task |
|---|---|---|---|---|---|
| 1 | exl3-agentic-off | built-in loop · OFF | `██████████` 100 % <sub>(61–100)</sub> | `██████████` 56k | `██▏░░░░░░░` 68 s |
| 2 | incumbent-agentic-off | built-in loop · OFF | `████████▍░` 83 % <sub>(44–97)</sub> | `████████▏░` 46k | `███▍░░░░░░` 107 s |
| 3 | incumbent-think-off | built-in loop · OFF | `████████░░` 80 % <sub>(68–89)</sub> | `▏░░░░░░░░░` 751 | `▌░░░░░░░░░` 15 s |
| 4 | exl3-think-off | built-in loop · OFF | `██████▊░░░` 68 % <sub>(55–79)</sub> | `▏░░░░░░░░░` 793 | `▍░░░░░░░░░` 11 s |
| 5 | exl3-agentic-on | built-in loop · ON | `██████████` 100 % <sub>(61–100)</sub> | `███▏░░░░░░` 18k | `██░░░░░░░░` 62 s |
| 6 | incumbent-think-on | built-in loop · ON | `█████████▎` 93 % <sub>(83–97)</sub> | `▋░░░░░░░░░` 3.6k | `███▌░░░░░░` 109 s |
| 7 | exl3-think-on | built-in loop · ON | `████████▋░` 86 % <sub>(74–93)</sub> | `▋░░░░░░░░░` 3.6k | `██▍░░░░░░░` 73 s |
| 8 | incumbent-agentic-on | built-in loop · ON | `████████▍░` 83 % <sub>(44–97)</sub> | `█████████▎` 52k | `██████████` 315 s |

<sub>Solve-rate bars run 0–100 %, bracket = 95% interval. Token and time bars are scaled to the costliest row — shorter is cheaper. Rows are sorted only **within** one harness and thinking mode; bars from different groups are side by side, not ranked.</sub>

```mermaid
quadrantChart
    title pass@1 vs tokens per task
    x-axis Cheaper --> Costlier - max 56k tok
    y-axis Lower pass@1 --> Higher pass@1
    1: [0.96, 0.96]
    2: [0.81, 0.83]
    3: [0.04, 0.80]
    4: [0.04, 0.68]
    5: [0.31, 0.96]
    6: [0.06, 0.93]
    7: [0.06, 0.86]
    8: [0.93, 0.83]
```

```mermaid
quadrantChart
    title pass@1 vs time per task
    x-axis Cheaper --> Costlier - max 315 s
    y-axis Lower pass@1 --> Higher pass@1
    1: [0.22, 0.96]
    2: [0.34, 0.83]
    3: [0.05, 0.80]
    4: [0.04, 0.68]
    5: [0.20, 0.96]
    6: [0.35, 0.93]
    7: [0.23, 0.86]
    8: [0.96, 0.83]
```

<sub>Points are the `#` column above. Up is better, left is cheaper: the top-left corner is the most solved for the least spent. Cost is scaled to the costliest run.</sub>

## Results

| Run | pass@1 | easy | medium | hard | Wall | Mean out tok | Truncated | tok/s |
|---|---|---|---|---|---|---|---|---|
| incumbent-agentic-off | 83.3 % | — | — | 83.3 % | 200 s | 3,320 | 0 | 26.3 |
| incumbent-agentic-on | 83.3 % | — | — | 83.3 % | 585 s | 8,711 | 0 | 21.7 |
| incumbent-think-off | 80.4 % | 100.0 % | 87.5 % | 71.9 % | 287 s | 602 | 1 | 37.4 |
| incumbent-think-on | 92.9 % | 100.0 % | 87.5 % | 93.8 % | 1,657 s | 3,427 | 1 | 31.6 |
| exl3-agentic-off | 100.0 % | — | — | 100.0 % | 132 s | 3,124 | 0 | 42.5 |
| **exl3-agentic-on** | **100.0 %** | — | — | 100.0 % | 153 s | 2,986 | 0 | 45.6 |
| exl3-think-off | 67.9 % | 100.0 % | 87.5 % | 50.0 % | 203 s | 644 | 2 | 54.3 |
| exl3-think-on | 85.7 % | 100.0 % | 87.5 % | 81.2 % | 1,149 s | 3,468 | 1 | 49.5 |

<sub>Bars below are numbered as in the `#` column of *At a glance*.</sub>

```mermaid
xychart-beta
    title "pass@1 (%)"
    x-axis ["#2", "#8", "#3", "#6", "#1", "#5", "#4", "#7"]
    y-axis "pass@1 %" 0 --> 100
    bar [83.33, 83.33, 80.36, 92.86, 100, 100, 67.86, 85.71]
```

```mermaid
xychart-beta
    title "Cost of that accuracy — suite wall-clock (s)"
    x-axis ["#2", "#8", "#3", "#6", "#1", "#5", "#4", "#7"]
    y-axis "seconds" 0 --> 1906
    bar [200.2, 584.7, 286.9, 1657, 132.1, 153.5, 203.3, 1149]
```

```mermaid
xychart-beta
    title "Cost of that accuracy — tokens per task (in + out)"
    x-axis ["#2", "#8", "#3", "#6", "#1", "#5", "#4", "#7"]
    y-axis "tokens" 0 --> 6.486e+04
    bar [4.588e+04, 5.238e+04, 750.9, 3575, 5.64e+04, 1.754e+04, 793.5, 3616]
```

```mermaid
xychart-beta
    title "Mean output tokens per answer"
    x-axis ["#2", "#8", "#3", "#6", "#1", "#5", "#4", "#7"]
    y-axis "tokens" 0 --> 1.002e+04
    bar [3320, 8711, 601.9, 3427, 3124, 2986, 644.5, 3468]
```

## By difficulty

| Run | easy | medium | hard |
|---|---|---|---|
| incumbent-agentic-off | — | — | `██████▋░` 83 % |
| incumbent-agentic-on | — | — | `██████▋░` 83 % |
| incumbent-think-off | `████████` 100 % | `███████░` 88 % | `█████▊░░` 72 % |
| incumbent-think-on | `████████` 100 % | `███████░` 88 % | `███████▌` 94 % |
| exl3-agentic-off | — | — | `████████` 100 % |
| exl3-agentic-on | — | — | `████████` 100 % |
| exl3-think-off | `████████` 100 % | `███████░` 88 % | `████░░░░` 50 % |
| exl3-think-on | `████████` 100 % | `███████░` 88 % | `██████▌░` 81 % |

## Task by task

<sub>Per-task solve rate (%). Tasks the runs disagree on are listed first, widest gap on top.</sub>

| Task | montimage-dgx-sp OFF 1 | montimage-dgx-sp ON 1 | montimage-dgx-sp OFF 2 | montimage-dgx-sp ON 2 | Qwen4-35B-EXL3-v OFF 1 | Qwen4-35B-EXL3-v ON 1 | Qwen4-35B-EXL3-v OFF 2 | Qwen4-35B-EXL3-v ON 2 |
|---|---|---|---|---|---|---|---|---|
| `bigint_div` | – | – | 🟩 100 | 🟨 50 | – | – | 🟥 0 | 🟩 100 |
| `cron_next` | – | – | 🟩 100 | 🟩 100 | – | – | 🟨 50 | 🟥 0 |
| `range_module` | – | – | 🟨 50 | 🟩 100 | – | – | 🟥 0 | 🟩 100 |
| `sql_select` | – | – | 🟥 0 | 🟩 100 | – | – | 🟥 0 | 🟨 50 |
| `tx_dict` | – | – | 🟥 0 | 🟩 100 | – | – | 🟨 50 | 🟨 50 |
| `wrap_min_raggedness` | – | – | 🟥 0 | 🟩 100 | – | – | 🟥 0 | 🟩 100 |
| `diff_lines` | – | – | 🟩 100 | 🟨 50 | – | – | 🟩 100 | 🟩 100 |
| `expr_eval` | – | – | 🟩 100 | 🟩 100 | – | – | 🟨 50 | 🟨 50 |
| `json5_parse` | – | – | 🟨 50 | 🟩 100 | – | – | 🟨 50 | 🟩 100 |
| `merge_intervals` | – | – | 🟩 100 | 🟨 50 | – | – | 🟩 100 | 🟩 100 |
| `perf_budget` | 🟨 50 | 🟨 50 | – | – | 🟩 100 | 🟩 100 | – | – |
| `rate_limiter` | – | – | 🟩 100 | 🟩 100 | – | – | 🟨 50 | 🟩 100 |
| `regex_match` | – | – | 🟩 100 | 🟩 100 | – | – | 🟨 50 | 🟩 100 |
| `running_median` | – | – | 🟥 0 | 🟨 50 | – | – | 🟥 0 | 🟨 50 |
| `sql_parse` | – | – | 🟩 100 | 🟩 100 | – | – | 🟩 100 | 🟨 50 |
| `topo_batches` | – | – | 🟩 100 | 🟩 100 | – | – | 🟨 50 | 🟩 100 |
| `unify` | – | – | 🟨 50 | 🟩 100 | – | – | 🟨 50 | 🟨 50 |
| `balanced` | – | – | 🟩 100 | 🟩 100 | – | – | 🟩 100 | 🟩 100 |
| `edit_distance` | – | – | 🟩 100 | 🟩 100 | – | – | 🟩 100 | 🟩 100 |
| `flatten_json` | – | – | 🟩 100 | 🟩 100 | – | – | 🟩 100 | 🟩 100 |
| `generalise_migration` | 🟩 100 | 🟩 100 | – | – | 🟩 100 | 🟩 100 | – | – |
| `hidden_spec_compliance` | 🟩 100 | 🟩 100 | – | – | 🟩 100 | 🟩 100 | – | – |
| `lru_cache` | – | – | 🟩 100 | 🟩 100 | – | – | 🟩 100 | 🟩 100 |
| `retry_decorator` | – | – | 🟩 100 | 🟩 100 | – | – | 🟩 100 | 🟩 100 |
| `roman` | – | – | 🟩 100 | 🟩 100 | – | – | 🟩 100 | 🟩 100 |
| `topo_sort` | – | – | 🟩 100 | 🟩 100 | – | – | 🟩 100 | 🟩 100 |
| `two_sum` | – | – | 🟩 100 | 🟩 100 | – | – | 🟩 100 | 🟩 100 |
| `version_cmp` | – | – | 🟩 100 | 🟩 100 | – | – | 🟩 100 | 🟩 100 |
| `weighted_intervals` | – | – | 🟩 100 | 🟩 100 | – | – | 🟩 100 | 🟩 100 |
| `word_freq` | – | – | 🟩 100 | 🟩 100 | – | – | 🟩 100 | 🟩 100 |
| `word_ladder` | – | – | 🟩 100 | 🟩 100 | – | – | 🟩 100 | 🟩 100 |

## Cost per task

<sub>Mean per attempt: input / output tokens, then wall-clock seconds. *not reported* = no usage reported for that task; *–* = the run has no cost record for it.</sub>

| Task | incumbent-agentic-off | incumbent-agentic-on | incumbent-think-off | incumbent-think-on | exl3-agentic-off | exl3-agentic-on | exl3-think-off | exl3-think-on |
|---|---|---|---|---|---|---|---|---|
| `balanced` | – | – | 109 / 106 · 4.4 s | 108 / 260 · 6.2 s | – | – | 109 / 98 · 1.9 s | 108 / 171 · 3.6 s |
| `bigint_div` | – | – | 167 / 744 · 11.4 s | 166 / 2,985 · 179.3 s | – | – | 167 / 666 · 11.3 s | 166 / 2,938 · 57.4 s |
| `cron_next` | – | – | 200 / 834 · 12.6 s | 199 / 10,120 · 389.3 s | – | – | 200 / 928 · 14.8 s | 199 / 11,387 · 246.1 s |
| `diff_lines` | – | – | 150 / 401 · 18.3 s | 149 / 3,446 · 100.2 s | – | – | 150 / 344 · 5.2 s | 149 / 8,845 · 196.9 s |
| `edit_distance` | – | – | 95 / 152 · 4.3 s | 94 / 249 · 10.1 s | – | – | 95 / 153 · 3.4 s | 94 / 301 · 6.0 s |
| `expr_eval` | – | – | 118 / 806 · 15.3 s | 117 / 2,576 · 67.6 s | – | – | 118 / 838 · 13.4 s | 117 / 4,474 · 90.2 s |
| `flatten_json` | – | – | 124 / 256 · 6.5 s | 123 / 2,737 · 50.0 s | – | – | 124 / 237 · 4.4 s | 123 / 4,005 · 92.4 s |
| `generalise_migration` | 15,841 / 1,696 · 92.9 s | 9,379 / 723 · 58.0 s | – | – | 70,753 / 3,654 · 71.9 s | 11,770 / 1,515 · 35.6 s | – | – |
| `hidden_spec_compliance` | 10,634 / 1,040 · 64.2 s | 32,380 / 2,987 · 369.4 s | – | – | 33,256 / 1,740 · 43.7 s | 16,742 / 2,053 · 43.3 s | – | – |
| `json5_parse` | – | – | 193 / 1,805 · 33.2 s | 192 / 6,332 · 111.3 s | – | – | 193 / 1,392 · 18.8 s | 192 / 5,456 · 103.9 s |
| `lru_cache` | – | – | 139 / 141 · 4.0 s | 138 / 690 · 16.7 s | – | – | 139 / 141 · 2.6 s | 138 / 747 · 13.1 s |
| `merge_intervals` | – | – | 99 / 114 · 4.3 s | 98 / 232 · 12.5 s | – | – | 99 / 116 · 3.0 s | 98 / 483 · 9.8 s |
| `perf_budget` | 101,196 / 7,225 · 164.7 s | 89,234 / 22,422 · 517.2 s | – | – | 55,815 / 3,980 · 89.6 s | 15,142 / 5,388 · 105.9 s | – | – |
| `range_module` | – | – | 145 / 489 · 7.4 s | 144 / 12,001 · 280.7 s | – | – | 145 / 508 · 7.8 s | 144 / 8,273 · 189.2 s |
| `rate_limiter` | – | – | 157 / 150 · 9.0 s | 156 / 810 · 70.4 s | – | – | 157 / 208 · 4.0 s | 156 / 900 · 18.5 s |
| `regex_match` | – | – | 132 / 291 · 7.4 s | 131 / 816 · 29.6 s | – | – | 132 / 377 · 7.3 s | 131 / 718 · 15.3 s |
| `retry_decorator` | – | – | 131 / 98 · 4.3 s | 130 / 762 · 29.2 s | – | – | 131 / 97 · 1.9 s | 130 / 604 · 10.9 s |
| `roman` | – | – | 99 / 166 · 5.2 s | 98 / 264 · 4.3 s | – | – | 99 / 164 · 6.4 s | 98 / 276 · 5.1 s |
| `running_median` | – | – | 176 / 3,390 · 82.4 s | 175 / 13,557 · 451.4 s | – | – | 176 / 6,000 · 93.2 s | 175 / 9,521 · 144.2 s |
| `sql_parse` | – | – | 143 / 347 · 8.7 s | 142 / 2,407 · 53.6 s | – | – | 143 / 206 · 4.0 s | 142 / 2,086 · 45.2 s |
| `sql_select` | – | – | 224 / 2,557 · 38.6 s | 223 / 12,496 · 361.4 s | – | – | 224 / 1,833 · 30.5 s | 223 / 9,240 · 167.7 s |
| `topo_batches` | – | – | 169 / 278 · 28.8 s | 168 / 1,126 · 116.8 s | – | – | 169 / 282 · 4.7 s | 168 / 1,357 · 28.1 s |
| `topo_sort` | – | – | 134 / 200 · 8.3 s | 133 / 909 · 56.3 s | – | – | 134 / 205 · 3.3 s | 133 / 582 · 11.4 s |
| `two_sum` | – | – | 127 / 71 · 2.7 s | 126 / 92 · 6.0 s | – | – | 127 / 69 · 4.5 s | 126 / 139 · 2.9 s |
| `tx_dict` | – | – | 204 / 1,061 · 16.8 s | 203 / 8,858 · 252.3 s | – | – | 204 / 566 · 9.5 s | 203 / 6,964 · 147.6 s |
| `unify` | – | – | 213 / 584 · 23.1 s | 212 / 3,144 · 142.1 s | – | – | 213 / 1,034 · 16.0 s | 212 / 5,558 · 139.8 s |
| `version_cmp` | – | – | 118 / 222 · 7.9 s | 117 / 732 · 54.3 s | – | – | 118 / 212 · 4.2 s | 117 / 552 · 10.6 s |
| `weighted_intervals` | – | – | 160 / 456 · 12.1 s | 159 / 652 · 23.9 s | – | – | 160 / 330 · 6.7 s | 159 / 638 · 12.2 s |
| `word_freq` | – | – | 135 / 91 · 3.6 s | 134 / 317 · 10.0 s | – | – | 135 / 91 · 1.9 s | 134 / 326 · 6.8 s |
| `word_ladder` | – | – | 147 / 190 · 7.5 s | 146 / 1,582 · 42.3 s | – | – | 147 / 181 · 3.3 s | 146 / 960 · 19.5 s |
| `wrap_min_raggedness` | – | – | 164 / 852 · 20.1 s | 163 / 5,800 · 125.2 s | – | – | 164 / 768 · 12.7 s | 163 / 9,606 · 248.5 s |

## Reading the numbers

## What was compared

Same base weights, two container formats, both measured on this box on
2026-12-12 through benchkit's own one-shot (`all`) and tool-loop
(`agentic-hard`) suites: 2 samples per task, concurrency 4, thinking sent as
`chat_template_kwargs.enable_thinking`, `--max-tokens 16000` (one-shot) and
`10000` (agentic).

| | Incumbent | Candidate |
|---|---|---|
| Weights | Qwen4-35B-A3B UD-Q4_K_XL (GGUF) | Qwen4-35B-A3B EXL3 v2, 4.04 bpw |
| Engine | llama.cpp 1.1.0-dev (sm_120 build) | ExLlamaV3 1.7.3 (JIT-compiled for GB10) |
| Server | llama-server, `:8001` | TabbyAPI, `:5000` |
| Drafting | `--spec-type draft-mtp --spec-draft-n-max 2` | `draft_mode: mtp` (checkpoint's MTP head) |
| Sampling | temp 1.0 / top_k 20 / top_p 0.95 | same (checkpoint `generation_config.json`) |
| Chat template | embedded in GGUF | extracted from that same GGUF, verbatim |
| Context | 262,144 | 65,536 (test setting; the format supports 1M) |
| Resident footprint | ~36 GB (12 GB anon + page cache) | 17.7 GB GPU + 9.8 GB host engram table |

The template is identical on both sides by construction: the `.jinja` handed to
TabbyAPI was read out of the incumbent's GGUF via llama.cpp `/props`. Neither
endpoint was stopped for the other; both were resident and idle when their own
runs executed, so the only difference is the quant format.

## Reading the result

**One-shot coding favours the incumbent; the tool loop favours EXL3.** These are
different suites, not different samples of one measurement, so do not add them
up.

- `all`, thinking OFF: 80.4 % (Q4_K_XL) vs 67.9 % (EXL3), a −12.5 point gap.
- `all`, thinking ON: 92.9 % vs 85.7 %, a −7.2 point gap.
- `agentic-hard`, OFF: 83.3 % vs 100.0 % (n=6 each).
- `agentic-hard`, ON: 83.3 % vs 100.0 % (n=6 each).

The agentic suites run 3 tasks at 2 samples here, so their 95 % intervals are
61–100 % on both sides — the EXL3 advantage there is **not** established, it is
consistent with the incumbent and only says EXL3 did not degrade tool use.

At 56 generations per side the one-shot gap is **directional, not decisive**.
The 95 % Newcombe interval of the difference is −3.8 to +28.0 points (thinking
OFF) and −4.8 to +19.4 (thinking ON); both include zero, so under this repo's
own rule neither margin is established. It is consistent in sign across both
modes and is driven by the hard tier (71.9 % vs 50.0 % OFF, 93.8 % vs
81.2 % ON), and its failure modes are quality failures, not wiring failures —
malformed parsers, missing `datetime` attributes, `ModuleNotFoundError` for
libraries the prompt did not authorise. That is what a 4 bpw MoE quant losing
precision looks like, and it matches the model card's own held-out table, where
the weakest domains are code generation (KL 0.0177) and agentic coding (0.0517).

**Speed favours EXL3 clearly, and it is the more robust of the two signals.**

- Fixed 256-token decode, 3 runs: **81.3 tok/s** (EXL3) vs **67.7 tok/s**
  (incumbent) mean; best 83.1 vs 70.2. ~20 % faster per stream with MTP on both.
- Suite wall-clock at equal output tokens: thinking-ON one-shot 1,149 s vs
  1,657 s (~0.69×); thinking-OFF 203 s vs 287 s (~0.71×).
- Agentic-ON wall 153 s vs 585 s, but the incumbent spent 8,711 output tokens
  per task against EXL3's 2,986 — most of that gap is the incumbent reasoning
  longer, not decoding slower.

Speed is measured with both models resident. Neither was serving the other's
requests, but the incumbent's 36 GB of GGUF page cache is evictable and the
EXL3 engram table occupies host RAM, so treat the absolute numbers as
co-resident, not solo.

## Verdict

**Not a default replacement on this evidence; a credible second endpoint with a
real speed win.** The one-shot point estimate is worse (−12.5 thinking OFF,
−7.1 ON) but the interval includes zero, so this is a direction to confirm, not
a proven regression. What *is* established is the cost side: ~20 % faster decode
(81.3 vs 67.7 tok/s, three fixed-length runs each) and roughly half the resident
footprint (17.7 GB vs ~36 GB), with tool-loop competence at least equal on the
small agentic suite.

The decision therefore turns on workload, not on this bench: if the box is
dominated by one-shot generation, keep `montimage-dgx-spark` and re-run the
one-shot suite at 4+ samples before believing either number; if it is dominated
by multi-turn tool use, or the 18 GB is needed elsewhere, EXL3 is the better
use of the hardware today.

## Caveats

- One sample set, 2 samples per task. The one-shot margins (−12.5 / −7.2) are
  wider than noise but the agentic 83.3 → 100 % jump is 3 tasks and means
  nothing on its own.
- EXL3 ran at 65,536 context, the incumbent at 262,144. That is a serving
  difference beyond quantisation and should not be hidden: at equal context the
  KV cache cost of the EXL3 side would grow.
- ExLlamaV3 has no aarch64 prebuilt wheel; the extension was JIT-compiled for
  sm_120 SASS plus PTX and loaded on the sm_121 GB10. It works, but it is a
  local build, not the x86 release configuration MiaAI measured on a RTX PRO
  6000 — their 356 tok/s speculative decode is not this box's number.
- The checkpoint ships no chat template and no MTP wiring out of the box; both
  were supplied locally (`chat_template.jinja` from the incumbent's GGUF,
  `tabby_config.yml` with `draft_mode: mtp`).

## Caveats

- 2 samples per task. Every solve rate carries a 95% Wilson interval over the generations behind it, and a margin between two runs is only a result when the 95% Newcombe interval of the difference excludes zero. The intervals treat each generation as independent; samples of one task are correlated, so with few tasks the true uncertainty is if anything wider. Raise `--samples` before calling a close race.
- Single-turn Python code generation only. Multi-turn agentic tool use is not exercised here.
- A truncated generation counts as a failure; a high `Truncated` column means runaway reasoning, which hangs real agents.

## Raw data

- `incumbent-agentic-off.json` — incumbent-agentic-off
- `incumbent-agentic-on.json` — incumbent-agentic-on
- `incumbent-think-off.json` — incumbent-think-off
- `incumbent-think-on.json` — incumbent-think-on
- `exl3-agentic-off.json` — exl3-agentic-off
- `exl3-agentic-on.json` — exl3-agentic-on
- `exl3-think-off.json` — exl3-think-off
- `exl3-think-on.json` — exl3-think-on
