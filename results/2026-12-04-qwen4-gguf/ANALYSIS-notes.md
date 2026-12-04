## Decision

**Best measured candidate mode: thinking ON.** It is the only Qwen4 mode with a clear capability signal: 89.3 % pass@1 on `all`, versus 76.8 % for the incumbent Qwen3.6 thinking-ON endpoint. It also cuts mean output tokens from 7,126 to 3,437 and suite wall-clock from 2,215 s to 1,326 s.

**Do not treat this as a blind production replacement yet.** The one-shot margin is large but not statistically decisive at two samples per task, the agentic runs show no efficiency win, and the candidate was measured through a freshly built llama.cpp master rather than the current tuned vLLM service. The right next step is a canary of Qwen4 thinking-ON as an alternate endpoint, especially if the workload is one-shot coding or memory footprint matters. If the workload is primarily multi-turn tool use at higher concurrency, the incumbent remains the safer default.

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

Qwen4 thinking-ON is a credible successor for one-shot coding: better directional correctness, much lower reasoning cost, fewer runaway truncations, and a much smaller memory footprint. It does not demonstrate an agentic efficiency advantage over the incumbent. Canary it with thinking ON; do not make non-thinking the default, and do not retire the vLLM service until llama.cpp master has proven stable at the concurrency this machine actually serves.
