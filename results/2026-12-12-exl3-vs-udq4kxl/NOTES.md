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
