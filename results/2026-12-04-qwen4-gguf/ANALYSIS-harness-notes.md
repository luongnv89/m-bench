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
