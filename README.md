![license](https://img.shields.io/badge/license-MIT-blue)
![python](https://img.shields.io/badge/python-3.10%2B-blue)
![validate](https://img.shields.io/badge/validate-28%2F28-brightgreen)
![reference hardware](https://img.shields.io/badge/reference%20hardware-DGX%20Spark%20GB10-76B900)

<p><img src="assets/logo/logo-mark.svg" width="64" alt="m-bench podium mark"></p>

# Find the best LLM setup for your own machine

Public leaderboards rank models on hardware you don't have, at settings you won't use,
through an agent that isn't yours. This benchmarks the whole stack — serving config,
thinking mode, and the coding agent you actually run — and ends in a config you serve.

[**Best recipe &rarr;**](#best-recipe-right-now) · [**Your harness &rarr;**](#your-harness-is-part-of-the-setup) · [**Quick start &rarr;**](#quick-start) · [**Findings &rarr;**](#what-the-campaigns-found)

## Best recipe right now

**Qwen4-35B-A3B UD-Q4_K_XL on llama.cpp, thinking ON.** It won the 2026-12-04 head-to-head on the DGX Spark and is now what serves behind `montimage-dgx-spark` there. The recipe is [`configs/qwen4-35b-a3b-gguf-llamacpp.sh`](configs/qwen4-35b-a3b-gguf-llamacpp.sh); it is a llama.cpp service recipe, not a `bench apply` vLLM config.

| | |
|---|---|
| Weights | `unsloth/Qwen4-35B-A3B-GGUF` — UD-Q4_K_XL, 35B MoE / 3B active |
| Serving | llama.cpp `1.1.0-dev` @ `72a780e` — CUDA/GB10, 262k context, 12 slots |
| Speculation | native MTP draft, accept up to 2 tokens — measured acceptance ~0.6-0.73 |
| Memory | ~32 GiB in the production 262k/12-slot shape; ~28.6 GiB in the measured 131k/4-slot benchmark shape |
| `all` | **89.3 %** pass@1 think-ON · 73.2 % think-OFF · hard tier **84.4 %** think-ON |
| `agentic-hard-v1` (historical) | **100 %** solve think-ON · 55.0 agent score through the built-in loop |
| pi `agentic-hard-v1` (historical) | **100 %** solve think-ON · **83.7** agent score · 6.4 calls vs 5.9 par |

Thinking mode is part of the recipe. ON costs more tokens than OFF, but OFF loses 16.1 points overall and 28.1 points on the hard tier; for hard coding work the extra reasoning is the product. The previous winner, `qwen3.6-35b-a3b-nvfp4`, remains the rollback recipe and still leads Qwen4 slightly in the built-in agentic loop; through pi, Qwen4 leads instead. Both pi runs solved every task, so that suite is saturated and the agent-score gap is directional rather than proof of a settled margin.

## How it works

```mermaid
graph LR
    A[Your endpoint<br/>any OpenAI-compatible URL] --> B[bench run / sweep]
    B --> C[Hidden executable tests<br/>+ workspace predicates]
    C --> D[Ranked report<br/>with confidence intervals]
    D --> E[bench apply --restart]
    E --> A
```

A setup is three things at once, and they interact — the same weights score 60.7 % or
80.4 % depending on one chat-template kwarg:

```mermaid
graph TD
    S[One setup] --> C[Serving config<br/>weights, quantisation, vLLM flags]
    S --> H[Harness<br/>built-in loop · pi · opencode · claude-code]
    S --> T[Thinking mode<br/>on / off]
```

| Principle | What it means here |
|---|---|
| Measured where it runs | Any OpenAI-compatible endpoint, your hardware, your flags |
| Both thinking modes, always | Separate rows — they are separate products |
| Cost next to accuracy | Output tokens, wall-clock, turns, truncation all reported |
| Two workload shapes | One-shot code generation and multi-turn tool calling disagree |
| Your agent counts too | `bench setup` benchmarks your daily editor config — skills, MCP, extensions included |
| The winner is installable | `bench apply <config> --restart` and you are serving it |
| Nothing scored on vibes | Hidden unit tests, each proven passable by a reference solution |

## Quick start

Install:

```bash
pip install -e .
```

Point it at your endpoint:

```bash
export BENCH_BASE_URL=http://localhost:8001/v1 BENCH_MODEL=my-model
```

Prove the tests are passable before trusting any score:

```bash
./bench validate
```

Run a suite:

```bash
./bench run --suite all --thinking --max-tokens 16000 --label "my-model think-ON"
```

Build the report:

```bash
./bench report results/*/my-model-think-*.json --title "My model" --verdict "..."
```

`validate` must print `28/28` (and `--suite agentic-all` must print `19/19`, `--suite
system1` `200/200`, `--suite system1-v2` `200/200`, `--suite system1-legacy` `23/23`). If it does not, the test is broken and no model score means anything.

### No server yet? Offline AI on a Mac

On an Apple Silicon Mac with 32 GB or more, one script sets up a local coding model and a
local decision model with llama.cpp. They listen on `127.0.0.1` only, and nothing starts
until you run `ai-on`:

```bash
offline/mac-setup.sh install     # add --dry-run to preview; downloads ~34 GiB
```

[Setup, measurements, Pi and memory limits &rarr;](docs/MAC-OFFLINE.md)

## Your harness is part of the setup

Half of what you run is not the model. It is the coding agent around it — its system
prompt, tool schemas, how much context it resends. Same weights, tasks and hardware,
four agents ([campaign](results/2026-08-20-pi-harness/REPORT-hard.md)):

| Harness | Agent score (`agentic-hard`) | Input tokens per task |
|---|---:|---:|
| claude-code | **68.2** | ~16k |
| opencode | 60.3 | ~179k |
| pi | 55.0 | ~119k |
| benchkit built-in loop | 44.9 | — |

Two ways to measure yours:

| Mode | Command | What varies |
|---|---|---|
| Isolated | `./bench harness run --harness opencode -m <provider>/<model> --suite agentic-hard` | The model alone — extensions, skills and MCP stripped |
| Live | `./bench setup --harness pi --suite agentic-hard` | Your daily setup, exactly as you experience it |

A live run writes `REPORT-live.md`, ending in a Suggestions section that ties numbers to
causes: context bloat traced to installed skills and MCP servers, turn-limit hits to
missing tools, low valid-call rates to schema mismatches. One rule — components inside a
live setup may call other models, so a live score measures the whole setup. Never quote it
as a model number.

[Adapter details, `--endpoint` injection, per-harness caveats &rarr;](docs/HARNESSES.md)

## What the campaigns found

| Campaign | Question | Answer |
|---|---|---|
| [2026-12-12](results/2026-12-12-exl3-vs-udq4kxl/REPORT.md) | Can Mia-AiLab's EXL3 v2 4.0 bpw checkpoint replace the Qwen4 UD-Q4_K_XL llama.cpp endpoint on the DGX Spark? | **No as the default; a real speed win.** ~20 % faster decode (81.3 vs 67.7 tok/s) and roughly half the resident RAM (17.7 vs ~36 GB), but one-shot pass@1 is 80.4 vs 67.9 think-OFF and 92.9 vs 85.7 think-ON — both 95 % intervals include zero, so the quant-related correctness gap is directional only. The tool loop ties-to-better at n=6. EXL3 is a second endpoint for speed- or RAM-bound work, not the new default. |
| [2026-12-04](results/2026-12-04-qwen4-gguf/REPORT.md) | Should `unsloth/Qwen4-35B-A3B-GGUF` replace Qwen3.6-35B-A3B-NVFP4? | **Yes, thinking ON.** 89.3 % vs 76.8 % one-shot pass@1, half the output tokens, roughly half the serving memory. Built-in agentic efficiency slightly favors the incumbent; the pi cross-check favors Qwen4 83.7 vs 74.2 at the same saturated solve rate. Margins remain noisy at n=2, so Qwen3.6 stays as rollback. |
| [2026-08-17](results/2026-08-17-thinking-mode/) | Does thinking mode help a coding agent? | **No.** Thinking off: same or better pass@1, ~13x fewer output tokens, ~32x lower wall-clock |
| [2026-08-18](results/2026-08-18-vllm-vs-ollama/) | vLLM vs ollama vs llama.cpp | vLLM wins from 3 concurrent clients up; prefix caching is off by default |
| [2026-08-20](results/2026-08-20-ornith-vs-qwen3.6/) | Should Ornith-1.5-35B-A3B replace Qwen3.6-35B-A3B? | **No.** Ties at its best config, −20 points at the config we deploy |
| [2026-08-20](results/2026-08-20-agentic-baseline/) | Can the winner drive a tool loop? | **Yes**, 16/16 in both modes. Thinking cuts turns 6.8 &rarr; 5.2 at no accuracy cost |
| [2026-08-20](results/2026-08-20-agentic-hard/) | Can a harder suite separate configs that both look perfect? | **Yes**, 54.6 vs 50.1 — efficiency against oracle par is what separates them |
| [2026-08-20](results/2026-08-20-pi-harness/REPORT.md) | Does the harness around the model change the answer? | **Yes, by as much as a model swap.** Same model, same tasks: 67.4 built-in loop, 76.7 `claude-code`, 77.4 `pi`, 79.3 `opencode` |
| [2026-08-20](results/2026-08-20-pi-harness/REPORT-hard.md) | On tasks that can still be failed, does the harness change the ranking? | **Yes.** `claude-code` 68.2, `opencode` 60.3, `pi` 55.0, built-in 44.9 — prefill spans ~16k to ~179k input tokens per task |
| [2026-08-21](results/2026-08-21/) | Can a free stealth cloud model drive a real tool loop? | **Yes.** 74.8 agent score, 96.9 % solve via opencode — every failure was a generation that never reasoned ([report](results/2026-08-21/REPORT.md)) |
| [2026-08-26](results/2026-08-26/) | Benchmarks harness: muse-spark-1.2 vs mimo-v2.5-free (opencode) | **mimo-v2.5-free wins.** Live: 56.7 vs 44.1 agent score; isolated: 71.0 vs 56.2. Both models scored better stripped of idle skills. Mimo's calls/par ratio (6.5/5.9) was nearly optimal; Muse Spark's was 2× par ([reports](results/2026-08-26/)) |
| [2026-09-04](results/2026-09-04/REPORT-flash-next-analysis.md) | Should Qwen3.8-Flash-Next replace Qwen3.6-35B-A3B for local hosting? | **No.** Wins only think-OFF (+7pp, noise); loses think-ON 58.9 vs 78.6 (21 truncated) and both agentic modes at 2–17× wall time. Solo tenant (~100 GB), shipped KV default fails this box's safety check |
| [2026-09-05](results/2026-09-05/REPORT-flash-next-v2-analysis.md) | Does updated Flash-Next HEAD change the verdict? | **No.** All deltas vs 09-04 within noise (85.7 / 53.6 / 87.5 / 81.2). Reliability fixed (ships bootable defaults, zero watchdog events) — accuracy did not move |
| [2026-09-14](results/2026-09-14/REPORT-minicpm5-2b-mlx-dspark-cap7.md) | Is MiniCPM5-2B via mlx-dspark good for agentic workflows on an M1 Max? | **Usable, but not strong.** Thinking OFF scored 36.6 vs 37.7 ON while using 3.5× fewer output tokens and 3.1× less wall time; the 6.2-point solve-rate delta is within noise |
| [2026-09-15](results/2026-09-15/REPORT-live.md) | Is the daily Devin CLI + SWE-2 Max setup any good, and does its live surface earn the tokens? | **Yes on both counts, surface aside.** 8/8 solved live, agent score 72.6 (efficiency-limited: 8.4 calls vs 5.9 par); isolated arm 71.3 — the +1.2 delta is noise. 86 skills + 1 MCP installed but 1 surface call in 67 — the surface was idle. First run through the new `devin` adapter |

The recurring lesson: benchmark both thinking modes on the workload you actually run,
through the agent you actually run it. Reasoning-trained models collapse without their
thinking block; non-reasoning models burn thousands of tokens with it. The right answer
flips between one-shot generation and tool loops, and swapping only the harness moved
identical weights by up to 23 points.

## The suites

| Suite | Tasks | What it covers |
|---|---|---|
| `core16` | 16 | Algorithms, data structures, parsing, Python idiom. **Saturated** — current models score 100 % |
| `hard12` | 12 | Regex-matching DP, relaxed-JSON parser, Vixie-cron `next_run`, bigint long division, nestable transactions, tiny SQL evaluator, weighted interval scheduling, first-order unification. Models land at 45–75 % |
| `all` | 28 | `core16` + `hard12` |
| `agentic` | 8 | Saturated foundational tool-calling floor — diagnoses broken tool use; not a headline ranking suite |
| `agentic-hard` | 3 | **Active small-file ranking tasks.** Hidden specification compliance, performance budgets and migration generalisation; saturated v1 tasks are retired. Ranked on solve rate; efficiency vs oracle par and token/time cost reported separately |
| `agentic-repo` | 3 | **Repository-scale tasks.** Tens of files per workspace, a declared aiohttp dependency, architecture docs and fixtures, and defects that must be reproduced across service boundaries |
| `agentic-all` | 19 | Complete agentic inventory for validation and historical reproduction; includes saturated tasks and is **not** a headline ranking suite |
| `agentic-hard-v1` | 8 | Pre-retirement archive of the original small-file ranking suite, kept for historical reproduction |
| `system1` | 200 | **Decision endpoints, v3.** 200 combined decision-and-reason questions across ten families: returns, triage, access, credentials, billing, routing, evidence, moderation, phishing and prompt injection. Quantities arrive precomputed; facts arrive in prose; six families include paraphrase pairs. 200 calls per model at `--samples 1`. Exact-match accuracy and `group_accuracy` next to per-question tokens, TTFT and wall-clock. [Dataset design](docs/SYSTEM1-DATASET.md) |
| `system1-v2` | 200 | v2 reference: 400 questions whose multi-step arithmetic favoured thinking models. Reproduces v2 results; not comparable with v3 |
| `system1-legacy` | 23 | Original 49-question decision suite, now saturated. Reproduces historical s1 scores; those scores cannot be compared with v2 |

## Commands

| Command | What it does |
|---|---|
| `./bench suites [-v]` | List suites and their tasks |
| `./bench validate` | Prove every task's hidden tests are passable |
| `./bench run` | Run a suite against an endpoint, write a result JSON |
| `./bench report *.json` | Build a Markdown report with mermaid charts |
| `./bench harness list` | Which coding harnesses are installed here |
| `./bench harness models` | Which models each can reach, from **your** config |
| `./bench harness run --harness opencode -m <p>/<m>` | Run a suite through a real coding agent |
| `./bench setup --harness pi` | Benchmark your live daily setup, with suggestions about it |
| `./bench configs` | List serving recipes, and which are sweepable |
| `./bench apply <name> [--restart]` | Install one as your live server config (serving host) |
| `./bench compare <model>...` | DGX box only: swap, run, restore, report |
| `./bench sweep --setup ...` | DGX box only: rank whole setups, not just models |

[Full walkthrough](docs/REPRODUCING.md) · [Agent runbook](AGENTS.md) · [Harnesses](docs/HARNESSES.md) · [Offline Mac](docs/MAC-OFFLINE.md) · [Roadmap](ROADMAP.md)

## Sweeping setups, not just models

`bench compare` sweeps the model. `bench sweep` takes an explicit matrix of setups and
ranks them:

```bash
./bench sweep --suite agentic-hard --title "27B dense vs 35B MoE" \
  --setup config=qwen3.6-35b-a3b-nvfp4,thinking=both \
  --setup config=qwen3.8-27b-nvfp4-dspark,thinking=both \
  --setup config=qwen3.6-35b-a3b-nvfp4,harness=opencode,model=montimage-dgx-spark \
  --dry-run
```

| Behaviour | Detail |
|---|---|
| Explicit matrix | Each `--setup` is one real combination; only `thinking=both` expands |
| One restart per config | Setups are grouped, so six setups over two configs restart twice |
| Every restart is gated | Refuses without `--yes-restart-endpoint`, and refuses outright when it cannot ask |
| Launcher restored | On success and on failure; a failing restore is reported, never buried |
| Ranked within a block | One harness, one thinking mode — a cross-harness winner would be reporting the harness |

Drop `config=` from every setup to sweep the harness and thinking axes against whatever is
already serving, without touching the launcher.

<details>
<summary>Why the ranking never crosses harnesses, and how noise is handled</summary>

The same weights score 67.4 through the built-in loop and 79.3 through opencode here, so a
single cross-harness "winner" would be reporting the harness rather than the setup. Each
block names its own winner on solve rate and quotes the 95% Newcombe interval of the
margin; an interval that includes zero is called a tie. Each solve rate carries its own
95% Wilson interval over the generations behind it, so more samples narrow it.

The ranking is rebuildable from the result files alone:

```bash
./bench report <dir>/*.json --setups
```

A sweep that finished but tripped over its report is not lost.

There is deliberately no "swap but do not restart" mode: it would measure the previous
config and file the result under the new one's name.

Not every recipe in `configs/` can be swept. `bench configs` marks the ones that cannot and
says why — a llama.cpp script, a standalone tunable server, and a secondary backend on its
own systemd unit are all fine recipes, just not drivable by the `vllm-qwen` machinery.

</details>

<details>
<summary>Why the tests are trustworthy</summary>

Every task ships a **reference solution**. `./bench validate` runs all 28 of them against
the same hidden tests the model will face. If it does not print `28/28`, the test is broken
and no model score means anything. Run it first, every time.

Scoring is pass@1 over executable tests, not string matching and not an LLM judge: the
model's largest fenced code block is extracted, the hidden tests are appended, and the
program runs in a subprocess. It passes or it does not.

The agentic suites are scored by a predicate over the final workspace state, never by what
the model claims it did.

When `hard12` saturates too, write the next one — see
[adding tasks](docs/REPRODUCING.md#adding-tasks-and-suites).

</details>

<details>
<summary>Why machine-local benchmarking, in full</summary>

Public benchmarks rank *models* on hardware you don't have, at settings you won't use.
This one answers a narrower and more useful question: of the things you could actually
serve on this box, which exact configuration should you run every day?

The answer is machine-local, and that is the point. The best setup for user A is routinely
the wrong one for user B — different GPU, different memory ceiling, different quantisation
available, different concurrency, different work. A published score cannot know any of
that. Running the suite on your own endpoint can.

A configuration is more than a model name — it's the model, the quantisation, the serving
flags, and the thinking mode, together. Those interact: the same weights score 60.7 % or
80.4 % on the same suite depending on one chat-template kwarg, and the right answer flips
between one-shot coding and tool loops.

The same model scores 12 points apart through four different tool loops, so the suites also
run through the coding agent you actually use (`pi`, `opencode`, `claude-code`). A model
your editor does not know about is reachable with `--endpoint <url>` on any of the three
harnesses. Nothing is written to your editor's configuration either way. And `bench setup`
drops the isolation instead: it measures your daily configuration as-is — extensions,
skills, MCP servers — and reports suggestions about that setup beside the score.

Built and used on an **NVIDIA DGX Spark (GB10)**, but the harness itself only needs a URL.

</details>

<details>
<summary>Serving configs you can adopt</summary>

[`configs/`](configs/) holds complete, benchmarked `vllm serve` recipes. Install one and
you have a server:

```bash
./bench apply qwen3.6-35b-a3b-nvfp4 --restart   # serving host only; restarts vllm-qwen
```

Each recipe is listed with its measured pass@1 and throughput, and the reasons its flags
are the way they are — MoE backends, MTP weight requirements, how the memory fraction is
computed. Architecture, ports and rollback: [SERVING.md](SERVING.md).

</details>

<details>
<summary>Repository layout</summary>

```
bench                  CLI entry point
benchkit/              the harness
  suites/              task definitions (core16, hard12) and the suite registry
  agentic/             the tool-calling suite: sandboxed workspace, tool schemas, agent loop
  harness/             adapters that run the same tasks through a real coding agent (pi, ...)
  references.py        a working solution for every task — the validation floor
  runner.py            generation, sandboxed test execution, scoring
  report.py            Markdown + mermaid report generator
  serving.py           optional: swap and restart the local vLLM service
  sweep.py             the setup matrix: grouping, approval gate, launcher restore
configs/               benchmarked, ready-to-run serving recipes
offline/               one-script offline AI setup for Apple Silicon Macs
results/               one dated directory per campaign: raw JSON, logs, REPORT.md
AGENTS.md              runbook for an AI agent driving the whole thing
ROADMAP.md             what is planned, and what is deliberately not
docs/REPRODUCING.md    how to reproduce or extend any of it
docs/MAC-OFFLINE.md    the offline Mac setup: measurements, Pi, memory limits
SERVING.md             the serving stack on the reference hardware
start-qwen.sh          the active launcher (systemd runs this; `bench apply` writes it)
router.py              OpenAI-compatible router fronting multiple vLLM backends
```

Results directories are append-only: a superseded campaign stays next to the one that
replaced it. Model weights and torch-compile caches are gitignored.

</details>

## Get started

```bash
pip install -e .
```

```bash
./bench validate
```

[**Reproduce a campaign &rarr;**](docs/REPRODUCING.md) · [**Benchmark your own setup &rarr;**](docs/HARNESSES.md) · [MIT licensed](LICENSE)
