# 2026-11-30 — Inkling-2-Mini swap trial

Raw runs from the candidate evaluation. **Not all files here are usable numbers.**

| File | Valid? | Why |
|---|---|---|
| `inkling-2-mini-think-on.json` | ✅ | candidate, `all`, 91.1 % pass@1 |
| `inkling-2-mini-agentic-on.json` | ✅ | candidate, `agentic-hard`, 87.5 % solve, agent score 42.8 |
| `incumbent-think-off.json` | ✅ | Qwen, `all`, 73.2 % — consistent with the 2026-10-13 campaign (82.1 %, difference within noise) |
| `incumbent-think-on.json` | ❌ | Qwen, `all`; two generations failed at transport with `Connection error` while the incumbent was being restarted |
| `incumbent-agentic-off.json` | ❌ | every generation 502: `Cannot connect to host 127.0.0.1:8801` |
| `incumbent-agentic-on.json` | ❌ | every generation 502, same cause |

The two agentic incumbent runs are the harness's fault, not the model's: an attempt to serve
the candidate on a side port exhausted unified memory, the incumbent's NCCL heartbeat failed,
and systemd restarted `vllm-qwen` mid-run. They are kept as the record of that failure and
must not be read as model scores. The published comparison uses the 2026-10-13 Qwen campaign
instead — same `suite_hash`, same settings.

See `results/2026-11-30-inkling-vs-qwen3.6/ANALYSIS.md` for the decision.
