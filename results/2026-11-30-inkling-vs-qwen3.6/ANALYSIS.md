# Inkling-2-Mini vs Qwen3.6-35B-A3B — decision note

**Question:** should `thinkingmachines/Inkling-2-Mini` replace `montimage-dgx-spark`
(`unsloth/Qwen3.6-35B-A3B-NVFP4`) on this DGX Spark?

**Verdict: no.** Accuracy is a statistical tie on both suites. Inkling is ~28 % slower per
token, 3× more verbose in tool loops, and 4.5× slower wall-clock on `agentic-hard`, with
3/16 generations hitting the 25-turn cap. There is no accuracy gain to pay for that.

## What was actually measured

| | Incumbent | Candidate |
|---|---|---|
| Model | Qwen3.6-35B-A3B-NVFP4 | Inkling-2-Mini (NVFP4/MXFP8, looped MoE) |
| Runtime | `mia-vllm-gb10` vLLM 0.26.1-dev | `vllm/vllm-openai:nightly` vLLM 0.34.1rc1-dev |
| Context served | 262144 | **32768** (262144 needs 58 GiB KV; only 45.6 GiB available at 0.62 util) |
| Speculation | MTP k=2 | DSpark k=7 |
| Reasoning | toggleable (`enable_thinking`) | **always on** (`reasoning_effort`; template has no off switch) |
| Suite hash | `all` `51c224…`, agentic `3fd513…` | identical |

Qwen numbers are the recorded 2026-10-13 campaign, not a re-run: the suite hashes and
config match exactly (`samples=2`, concurrency 4), so they are directly comparable.
Inkling was measured fresh on 2026-11-30, served on :8801 with the incumbent stopped.

## Results

### One-shot coding — `all` (28 tasks × 2)

| | pass@1 | 95 % CI | decode tok/s | mean out tok | TTFT | wall |
|---|---|---|---|---|---|---|
| **Inkling-2-Mini** | **91.1 %** (51/56) | 80.7–96.1 | 34.0 | 4473 | 116.8 s | 2006 s |
| Qwen3.6 think-ON | 82.1 % (46/56) | 70.2–90.0 | 47.0 | 6711 | 124.8 s | 2051 s |
| Qwen3.6 think-OFF | 82.1 % (46/56) | 70.2–90.0 | 44.4 | 826 | 0.5 s | 266 s |

Inkling − Qwen(ON) = **+9.0 pp, 95 % CI −4.0…+21.9 → includes zero: not a win.**
Inkling writes 33 % fewer tokens but decodes 28 % slower, so suite wall-clock is a wash.

### Agentic tool loop — `agentic-hard` (8 tasks × 2)

| | solve | 95 % CI | calls vs par | turns | mean out tok | turn-limit | wall |
|---|---|---|---|---|---|---|---|
| **Inkling-2-Mini** | **87.5 %** (14/16) | 64.0–96.5 | 14.2 vs 5.9 | 10.6 | 6858 | **3** | **1061 s** |
| Qwen3.6 think-ON | 93.8 % (15/16) | 71.6–99.4 | 11.8 vs 5.9 | 7.8 | 2230 | 0 | 238 s |
| Qwen3.6 think-OFF | 93.8 % (15/16) | 71.6–99.4 | 10.6 vs 5.9 | — | 1146 | 0 | 153 s |

Inkling − Qwen(ON) = **−6.3 pp, 95 % CI −30.3…+17.6 → includes zero: not a loss either.**
But the cost is unambiguous: **4.5× wall-clock, 3.1× output tokens, 2.4× par tool calls.**
Three of 16 generations ran to the 25-turn cap (and still passed on workspace state),
and the only task it failed outright, `perf_budget`, failed on merit — both samples
produced a quadratic implementation (`scaled 14.3× when the input grew 4×`).

## Deployment constraints found

1. **It cannot share the box.** Incumbent needs ~74 GB, candidate ~26 GB, other
   containers ~17 GB, against 119 GB unified. A co-tenancy attempt crashed the
   incumbent's NCCL heartbeat; systemd restored it. Any trial requires a full swap.
2. **No fast mode.** Qwen think-OFF answers in 0.5 s TTFT / 826 tokens; Inkling always
   reasons, so its floor is ~117 s to first visible token. For interactive agents that is
   the difference between usable and not.
3. **Context is capped at 32k here** (58 GiB KV needed for 256k vs 45.6 GiB available).
   Irrelevant to these suites, but it is not a drop-in for 256k workloads.
4. **Tool calling works** — `inkling` parser + template round-trip cleanly
   (`finish_reason: tool_calls`, valid JSON args, 95.6 % valid-call rate). The agentic
   scores are real, not a wiring artifact.

## Caveats

- n is small: 56 one-shot generations and 16 agentic generations. Both intervals are
  wide; a 6–9 pp difference is not resolvable at this sample size. Raising `--samples`
  would narrow it, but it cannot change the efficiency verdict, which is measured.
- The candidate ran one arm only. Its chat template contains no `enable_thinking`
  variable, so the harness's OFF and ON requests are byte-identical apart from the token
  cap; running both would have measured the same product twice.
- Model card warns of "repetitive reasoning" and "long reasoning loops" under agentic
  load. That is exactly what the turn-cap hits and 2.4× par call count show.

## Recommendation

Keep `qwen3.6-35b-a3b-nvfp4` as the served model. Re-test Inkling only if a future
checkpoint adds a genuine low-effort mode, or if a workload values its multimodal input
enough to pay 4.5× agent wall-clock. Do not add a `configs/` recipe for it yet — it has
no measured advantage to record.

## Reproduce

```bash
# candidate (incumbent stopped, full box)
CTX=32768 bash /tmp/serve-inkling-full.sh
./bench run --suite all --samples 2 --label "inkling-2-mini think-ON" --thinking \
  --max-tokens 16000 --base-url http://127.0.0.1:8801/v1 --model inkling-2-mini
./bench run --suite agentic-hard --samples 2 --label "inkling-2-mini agentic-ON" --thinking \
  --max-tokens 10000 --base-url http://127.0.0.1:8801/v1 --model inkling-2-mini
# restore
systemctl --user start vllm-qwen
```
