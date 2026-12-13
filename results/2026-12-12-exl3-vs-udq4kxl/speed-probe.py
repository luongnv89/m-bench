#!/usr/bin/env python3
"""Raw throughput probe: fixed prompt, fixed output length, 3 runs per endpoint.

Usage: speed-probe.py <base-url> <model> [max_tokens] [label]
Reports wall time, decode tok/s (excluding TTFT) and end-to-end tok/s.
"""
import json
import sys
import time
import urllib.request

BASE = sys.argv[1]
MODEL = sys.argv[2]
MAX_TOKENS = int(sys.argv[3]) if len(sys.argv) > 3 else 256
LABEL = sys.argv[4] if len(sys.argv) > 4 else MODEL

PROMPT = (
    "Write a Python implementation of a thread-safe LRU cache with TTL expiry, "
    "including docstrings and a small usage example."
)


def one():
    body = json.dumps({
        "model": MODEL,
        "messages": [{"role": "user", "content": PROMPT}],
        "max_tokens": MAX_TOKENS,
        "stream": True,
        "stream_options": {"include_usage": True},
        "temperature": 1.0,
        "top_k": 20,
        "top_p": 0.95,
    }).encode()
    req = urllib.request.Request(
        f"{BASE}/chat/completions", data=body,
        headers={"Content-Type": "application/json"})
    t0 = time.time()
    ttft = None
    out_tok = 0
    usage = None
    with urllib.request.urlopen(req, timeout=600) as r:
        for line in r:
            line = line.strip()
            if not line.startswith(b"data: "):
                continue
            payload = line[6:]
            if payload == b"[DONE]":
                break
            try:
                d = json.loads(payload)
            except Exception:
                continue
            if d.get("usage"):
                usage = d["usage"]
            for ch in d.get("choices") or []:
                piece = (ch.get("delta") or {}).get("content")
                if piece:
                    if ttft is None:
                        ttft = time.time() - t0
                    out_tok += 1
    wall = time.time() - t0
    n_out = (usage or {}).get("completion_tokens") or out_tok
    return wall, ttft or 0.0, n_out


rows = []
for i in range(3):
    wall, ttft, n = one()
    dec_tps = (n - 1) / (wall - ttft) if wall > ttft and n > 1 else 0.0
    e2e_tps = n / wall if wall else 0.0
    rows.append((wall, ttft, n, dec_tps, e2e_tps))
    print(f"{LABEL} run{i+1}: {n} tok, wall {wall:.2f}s, ttft {ttft:.2f}s, "
          f"decode {dec_tps:.1f} tok/s, e2e {e2e_tps:.1f} tok/s", flush=True)

best = max(r[3] for r in rows)
mean = sum(r[3] for r in rows) / len(rows)
print(json.dumps({"label": LABEL, "model": MODEL, "base": BASE,
                  "max_tokens": MAX_TOKENS, "best_decode_tps": round(best, 1),
                  "mean_decode_tps": round(mean, 1),
                  "runs": [{"wall": round(r[0], 2), "ttft": round(r[1], 2),
                            "tokens": r[2], "decode_tps": round(r[3], 1)}
                           for r in rows]}, indent=1))
