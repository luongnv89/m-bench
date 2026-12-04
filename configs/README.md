# Known-good serving configs

Each file here is a complete, working `vllm serve` invocation that has been run and
benchmarked on the hardware below. Pick one, install it, restart — you have a server.

```bash
./bench configs                              # list them
./bench apply qwen3.6-35b-a3b-nvfp4          # install as start-qwen.sh
./bench apply qwen3.6-35b-a3b-nvfp4 --restart   # ...and restart the service
```

`apply` copies the recipe over `start-qwen.sh`, which is what the `vllm-qwen`
systemd unit executes. Nothing else changes: same port, same
`--served-model-name`, so clients never notice a swap.

## Reference hardware

NVIDIA **DGX Spark (GB10)** — 119 GB unified CPU/GPU memory, 20 ARM cores
(Cortex-X925 + A725), CUDA arch `sm_121a`. On different hardware treat
`--gpu-memory-utilization`, `--max-model-len` and the backend flags as starting
points, not gospel.

## The recipes

System One "98 %"-class measurements below were collected on the original
49-question `system1` dataset, now named `system1-legacy`; they are kept as
history. Measured on the 400-question v2 default (2026-10-09): the incumbent
**Qwen3.6-35B with thinking enabled leads the full roster at 98.6 %**
(CI 97.6–99.2, same weights 61.8 % think-OFF); Mercury Decide :free 86.5 %,
**Jev `jev-1.13.0` 79.5 %** (CI 76.6–82.2), Nimble-9B 68.0 % as-scored,
Kev-4B bf16 59.8 %, Laya 33.5 % — see
[`../results/2026-10-09-system1-v2-v1-roster/REPORT.md`](../results/2026-10-09-system1-v2-v1-roster/REPORT.md)
and [`../results/2026-10-09-system1-v2-kev4b-vs-jev/REPORT-nimble-v2.md`](../results/2026-10-09-system1-v2-kev4b-vs-jev/REPORT-nimble-v2.md).
Jev stays the s1 baseline: the Qwen-ON number comes from the incumbent's own
plain-chat endpoint at ~9 s/question, not the typed s1 contract.

**v3 became the default `system1` on 2026-10-10.** It precomputes the
arithmetic that decided v2. At 200 calls per model: gpt-6.1-sol medium 100.0 %,
gpt-6-luna max 99.5 %, Qwen3.6 think-ON 97.0 %, **Jev 95.5 %** (CI 91.7–97.6,
0.22 s/question), Qwen3.6 think-OFF 85.0 %, Kev-4B 71.0 %. See
[`../results/2026-10-10-system1-v3-200/REPORT.md`](../results/2026-10-10-system1-v3-200/REPORT.md).
The v2 numbers in the table below are `system1-v2` measurements.

| Config | Model | Quant | VRAM budget | Image digest | Measured | Use it when |
|---|---|---|---|---|---|---|
| `qwen4-35b-a3b-gguf-llamacpp` | Qwen4-35B-A3B | UD-Q4_K_XL GGUF | ~32 GiB | llama.cpp 1.1.0-dev @ `72a780e` | **89.3 % pass@1 think-ON**, **100 % agentic solve**, pi agent score 83.7 | **Current winner/default.** +12.5 one-shot over Qwen3.6; llama.cpp service recipe, not a vLLM `bench apply` target |
| `qwen3.6-35b-a3b-nvfp4` | Qwen3.6-35B-A3B | NVFP4 | 0.62 (~74 GB) | `@sha256:1962734…` | **82.1 % pass@1**, **100 % agentic**, 47.8 tok/s | **Previous winner / rollback.** Best tuned vLLM recipe; keep until llama.cpp has a longer stability record |
| `ornith-1.5-35b-a3b-nvfp4` | Ornith-1.5-35B-A3B | NVFP4 | 0.62 (~74 GB) | `@sha256:1962734…` | 80.4 % pass@1, 38.9 tok/s | Runner-up. Fewer output tokens per answer, but it collapses without its reasoning block |
| `qwen3.8-27b-nvfp4-dspark` | Qwen3.8-27B (dense) | NVFP4 | 0.70 | `v0.27.1-aarch64` | 96.9 % on core16 only | Dense-model comparison; much slower TTFT for agent loops |
| `qwen3.8-27b-nvfp4-tunable` | Qwen3.8-27B (dense) | NVFP4 | env-tunable | — | — | Sweeping speculative-decoding settings (`K`, `DRAFTER`, `SPEC`) |
| `gemma4-12b-w4a16` | Gemma 4 12B | QAT W4A16 | 0.16 | built from `@sha256:1962734…` | — | Small secondary backend alongside the primary, on port 8802 |
| `llamacpp-qwen3.8-27b-bench.sh` | Qwen3.8-27B GGUF | Q4_K_M | — | ~11.6 tok/s | — | llama.cpp comparison, not a vLLM recipe |
| `typesafe-jev-shim.py` | TypeSafe Jev `jev-latest` (resolved `jev-1.13.0`) | — (hosted API) | — | — | **79.5 % accuracy on `system1` v2** (CI 76.6–82.2, n=800) — the current s1 baseline — 0.24 s/question (WAN); legacy `system1-legacy`: 98.0 %, 0.3 s/question, 38 out-tok; see [`../results/2026-10-09-system1-v2-kev4b-vs-jev/REPORT.md`](../results/2026-10-09-system1-v2-kev4b-vs-jev/REPORT.md) and [`../results/2026-09-30/REPORT-jev-s1.md`](../results/2026-09-30/REPORT-jev-s1.md) | `typesafe` backend of the standard s1 endpoint (`s1_gateway.py`, see [`../docs/S1-ENDPOINT.md`](../docs/S1-ENDPOINT.md)); needs `TYPESAFE_API_KEY` |
| `s1_gateway.py` `S1_BACKEND=kev` | `jaredpalmer/kev-4b` via `kev.serve` (LoRA-16 on Qwen3.5-4B-Base) | bf16 | ~15 GiB, coexists with the incumbent | — | **59.8 % accuracy on `system1` v2** (CI 56.3–63.1, n=800) — loses every family to Jev; legacy `system1-legacy`: 95.9 %, inside noise of Jev; 0.077 s/question local; see [`../results/2026-10-09-system1-v2-kev4b-vs-jev/REPORT.md`](../results/2026-10-09-system1-v2-kev4b-vs-jev/REPORT.md) | **Local, keyless fallback** for the s1 endpoint (`KEV_BASE_URL`, no API key) — not a drop-in Jev replacement on v2 decision quality |
| `s1_gateway.py` `S1_BACKEND=nimble` | Bespoke-Nimble-9B (`ollama pull nimble`, merged Q8_0) | Q8_0 | ~9.5 GiB via Ollama | Ollama ≥ 0.35 | **71.6 % on `system1` v2 optioned questions** (544/760; 68.0 % as-scored — 40 open-question gens failed at transport: Ollama caps `criteria` at 26 vs the gateway's 64-token fallback); legacy `system1-legacy`: 98.0 % tied Jev, 0.5 s/question, 1 out-tok; see [`../results/2026-10-09-system1-v2-kev4b-vs-jev/REPORT-nimble-v2.md`](../results/2026-10-09-system1-v2-kev4b-vs-jev/REPORT-nimble-v2.md) | **Strongest measured local backend** — clearly ahead of Kev-4B, but no longer Jev-parity on v2 and open questions are unscorable through today's gateway. Ollama's native `/v1/systemone` implements the Jev contract, so the gateway translator is shared verbatim with `typesafe` |
| `s1_gateway.py` `S1_BACKEND=systemone` | OpenRouter `inception/mercury-decide:free` | — (hosted native decision API) | No local weights | — | **86.5 % accuracy on `system1` v2** (CI 84.0–88.7, n=800) — beats hosted Jev on v2; 0.49 s/question, no throttling this run; legacy `system1-legacy`: 98.0% (96/98), **F1 1.000 on 16 phishing emails**; see [v2 report](../results/2026-10-09-system1-v2-v1-roster/REPORT.md) and [legacy report](../results/2026-10-01-mercury-decide-rerun/REPORT.md) | Optional hosted backend, not shared default. Set `S1_DECISION_URL`, `S1_MODEL`, `S1_API_KEY`; free-tier 20 requests/minute still applies with increased daily allowance |
| `s1_gateway.py` `S1_BACKEND=laya` | `convaiinnovations/laya` `typed-decisions` checkpoint (ModernBERT scorer) | — | ~843 MB, in-process | `laya` pip pkg | **33.5 % accuracy on `system1` v2** (CI 30.3–36.8, n=800) — near chance on the multi-step families; legacy `system1-legacy`: 73.5 % (CI 64–81); CPU-bound both runs; see the same reports | **Not a Jev replacement at this checkpoint.** Kept as a backend because the contract is satisfied; re-test if a GPU slot frees or a newer checkpoint lands |
| (no recipe — evaluated, not adopted) | Qwen3.8-Flash-Next NVFP4 (Mia-AiLab, 99 GB, PLE-offload, solo tenant) | NVFP4+MXFP8 | ~100 GB, KV cut 22→18 GiB to fit | `vllm/vllm-openai:qwen38-flash-next` | 87.5 % think-OFF / 58.9 % think-ON / 87.5 % agentic-OFF / 87.5 % agentic-ON — see [`../results/2026-09-04/REPORT-flash-next-analysis.md`](../results/2026-09-04/REPORT-flash-next-analysis.md) | **Not adopted.** Only win is think-OFF (+7pp, noise); loses think-ON and both agentic modes, 2–3× slower, shipped defaults fail this box's safety check |
| `lfm2.5-24b-a2b-fp8` (evaluated, not adopted) | LFM2.5-24B-A2B (Liquid, hybrid conv/GQA MoE, 2.45B active) | FP8 block (official) | 0.62 + 32 GiB KV pin | `@sha256:1962734…` | 71.4 % think-ON / 60.7 % think-OFF (always thinks; 23/56 truncated at 6k) / 87.5 % agentic both modes, 27–28 tok/s — see [`../results/2026-10-13-lfm2.5-vs-qwen3.6/REPORT.md`](../results/2026-10-13-lfm2.5-vs-qwen3.6/REPORT.md) | **Not adopted.** Trails Qwen3.6 on every arm, 2–4× agentic output tokens, 77–81 % valid tool calls. Re-test with NVFP4 or a drafter |

"Measured" links to the campaign in [`../results/`](../results/) that produced it.
Where a cell is blank, that config has not been put through the coding suite.

## Which recipes `bench sweep` can drive

`bench sweep` installs a recipe over `start-qwen.sh` and restarts the `vllm-qwen` systemd
unit, so a recipe is sweepable only if it declares a literal `MODEL_ID="..."` (the one line
`serving.py` can read back and report) **and** `NAME="vllm-qwen"` (the unit that actually
gets restarted). `bench configs` marks the rest and says why:

| Config | Sweepable | Why not |
|---|---|---|
| `qwen3.6-35b-a3b-nvfp4` | yes | — |
| `qwen4-35b-a3b-gguf-llamacpp` | no | llama.cpp, not vLLM, and no `MODEL_ID=` line; install as `qwen4-llamacpp.service` rather than through `bench apply` |
| `ornith-1.5-35b-a3b-nvfp4` | yes | — |
| `qwen3.8-27b-nvfp4-dspark` | yes | — |
| `qwen3.8-27b-nvfp4-tunable` | no | No `MODEL_ID=` line (it parameterises `MODEL=` instead) — the reason `bench configs` prints. It also runs as `qwen38-4bit` on port 8002, a standalone server for sweeping `K`/`DRAFTER`/`SPEC` by hand |
| `gemma4-12b-w4a16` | no | Runs as `vllm-gemma` on port 8802 — a secondary backend, so restarting `vllm-qwen` would not serve it |
| `llamacpp-qwen3.8-27b-bench` | no | llama.cpp, not vLLM, and no `MODEL_ID=` line at all |
| `typesafe-jev-shim` | no | Hosted TypeSafe API behind the s1 gateway on port 8123 — there is no local model unit for `bench sweep` to restart |
| `s1_gateway` (nimble/laya/kev/systemone/proxy backends) | no | The s1 endpoint serves typed decisions on port 8123, not the coding suite — backend selection is `S1_BACKEND`, an env change, not a `start-qwen.sh` swap |

None of that makes them bad recipes. To make one sweepable, give it a literal
`MODEL_ID="..."` and `NAME="vllm-qwen"` — that is all the sweep machinery reads.

## What makes these configs non-obvious

- **MoE models need the `mia-vllm-gb10-linear-b12x` image** plus `--moe-backend` and
  `--linear-backend flashinfer_b12x`. The stock aarch64 image will not serve them well.
  The dense Qwen3.8 recipe's flags are *not* interchangeable with the MoE ones.
- **MTP speculative decoding** (`--speculative-config '{"method":"mtp",...}'`) needs MTP
  weights in the checkpoint. Check `model.safetensors.index.json` for `mtp.` keys before
  enabling it, or startup fails.
- **`--gpu-memory-utilization` is a fraction of the whole unified pool**, not of free
  memory. Two backends must sum to well under 1.0.
- **Draft slots come out of the batch token budget.** `k * max_num_seqs` above
  `--max-num-batched-tokens` makes the scheduler's token count negative at startup.
- **Thinking defaults matter more than any flag, and the right default depends on the
  workload.** For one-shot code generation `enable_thinking: false` is the single biggest
  win; for multi-turn tool loops thinking is free and cuts turns by a quarter. See the
  campaign reports.
- **Tool calling needs its own flags.** `--enable-auto-tool-choice` plus a
  `--tool-call-parser` that matches the model's template, or the `agentic` suite scores
  zero for reasons that have nothing to do with the model.

## Adding your own

Copy the closest recipe, change `MODEL_ID`, benchmark it, and add a row above with the
result. A config without a measured row is a guess, not a known-good config.
