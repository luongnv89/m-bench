# Offline AI on an Apple Silicon Mac

One script gives a MacBook two local models that work without internet:

| Model | Used for | Download | API |
|---|---|---|---|
| `ggml-org/Qwen4-35B-A3B-GGUF:Q4_K_M` | coding, chat | ~31 GiB, 3 files | `/v1/chat/completions` |
| `ggml-org/Kev-4B-GGUF:Q4_K_M` | typed decisions (choose, score, yes/no) | ~3 GiB | `/v1/systemone` |

llama.cpp serves both from one router at `http://127.0.0.1:9931`.

- **Off by default.** Nothing starts at login: no launchd entry, no `brew services`, no Login Item.
- **This Mac only.** The server listens on `127.0.0.1` and rejects requests from web pages
  on other sites. It has no API key, so any program running on the Mac can use it.
- **llama.cpp, not Ollama.** Ollama could not load Qwen4 on 32 GB.

## Requirements

- Apple Silicon with **32 GB of memory or more**. Install refuses smaller Macs; `--force` overrides that.
- [Homebrew](https://brew.sh), and about 44 GiB of free disk space for the first install.
- llama.cpp build 13368 (1.2.0) or newer, the oldest build tested here. The script installs or
  upgrades it. Builds from before October 2026 cannot load Kev-4B.

## Install

```bash
git clone https://github.com/luongnv89/m-bench.git
cd m-bench
offline/mac-setup.sh install
```

Add `--dry-run` to see every step first. Running install again changes nothing and downloads
nothing. If a download is interrupted, run install again to resume it. The model folder is the
usual Hugging Face cache; `LLAMA_CACHE`, `HF_HUB_CACHE` and `HF_HOME` work, and install remembers it.

Install skips the optional vision file of Qwen4 (`mmproj`), so this setup handles text only.

| Option | Effect |
|---|---|
| `--prefix DIR` | Install under `DIR` instead of `~/.local` |
| `--ctx N` | Context size of the coding model |
| `--port N` | Port, if 9931 is taken |

Install stops if an `ai-on`, `ai-off` or `ai-status` from somewhere else is already in the
target folder. If `~/.local/bin` is not in your `PATH`, it says so; it does not edit shell files.

## Daily use

| Command | Effect |
|---|---|
| `ai-on` | Start the router and load Qwen4 |
| `ai-on decide` | Load Kev-4B |
| `ai-on all` | Load both |
| `ai-off` | Stop everything and free the memory |
| `ai-off decide` | Unload Kev-4B only |
| `ai-status` | Show what is loaded and how much memory is wired |

A model that is idle for 30 minutes goes to sleep and its memory is freed. The next request
wakes it, and so does `ai-on`.

Settings are in `~/.local/share/m-bench-offline/settings`, next to `router.log`. For a single
run, set `AI_CTX`, `AI_PORT` or `AI_IDLE_SECONDS` in the environment. They are read only when
the router starts, so run `ai-off` first.

To benchmark the model with this repo:

```bash
export BENCH_BASE_URL=http://127.0.0.1:9931/v1
export BENCH_MODEL=ggml-org/Qwen4-35B-A3B-GGUF:Q4_K_M
./bench run --suite core16 --concurrency 1 --thinking --max-tokens 16000 --label "mac qwen4 think-ON"
```

The Qwen4 scores published elsewhere in this repo come from another quantisation on a DGX
Spark. They are not scores for this setup.

## Self-test

```bash
offline/mac-setup.sh self-test          # about a minute; --all also measures both models together
```

It loads each model, asks it something, runs `ai-off`, and prints your numbers next to the
reference. It fails if a model does not load or answer, if anything listens beyond `127.0.0.1`,
if `ai-off` leaves a process or an open port, or if launchd has an entry for llama.cpp. Speed and
memory are printed for comparison and never fail the test.

### Reference measurements

MacBook Pro M1 Max, 32 GB, macOS 27.3.1, llama.cpp 1.2.0 (build 13368), 2026-12-25:

| | Qwen4 alone | Qwen4 + Kev | Kev alone |
|---|---:|---:|---:|
| Generation | 42–45 tok/s | 38–41 tok/s | — |
| Prompt processing | 510–630 tok/s | ~610 tok/s | — |
| Wired memory, 64K context | ~24 GiB | ~27.5 GiB | ~7 GiB |
| Wired memory, 128K context | ~25 GiB | not measured | — |
| Load time | 7–31 s | +5 s for Kev | 1–5 s |

Wired memory is the total for the Mac, including about 3 GiB that macOS always holds, so Qwen4
itself takes about 21 GiB at 64K. Load time depends on how much of the file is still in the disk
cache. Kev reads a prompt and picks an answer without generating text, so it has no generation speed.

Model revisions tested: Qwen4 `3491e7c`, Kev-4B `d924f2e`. A new install downloads the latest
revision, which for Kev-4B is already a newer one.

**Measure memory as wired pages**, as `ai-status` does with `vm_stat`. The process size (RSS) in
Activity Monitor or `ps` shows about 1 GB for a loaded Qwen4, because its weights are memory-mapped
and held by the GPU.

## Memory limits

| Mac | Default context | `ai-on all` |
|---|---|---|
| under 32 GB | install refuses | — |
| 32–47 GB | 64K | Works, but uses ~27.5 GiB: close heavy apps first |
| 48 GB and up | 128K | Should fit; not measured |

On a 32 GB Mac, load Kev only while you need it, then run `ai-off decide`.

## Connect Pi

The install script never touches Pi's settings. These steps change them, and you run them yourself.

1. Run `ai-on`, then start **interactive** `pi`. The llama.cpp provider exists only there:
   `pi -p --model llama.cpp/...`, `pi --list-models` and `pi auth login llama.cpp` report an unknown provider.
2. Type `/login llama.cpp`. Use the URL `http://127.0.0.1:9931` and leave the key empty.
3. Type `/model` and pick `ggml-org/Qwen4-35B-A3B-GGUF:Q4_K_M`. The list shows only loaded or sleeping models.

**The model is not in the list?** If you have `enabledModels` in `~/.pi/agent/settings.json`,
`/model` opens on that short list. Press Tab to show all models, or add this entry to `enabledModels`:

```json
"llama.cpp/ggml-org/Qwen4-35B-A3B-GGUF:Q4_K_M"
```

**The first answer is slow.** Pi's system prompt and tools take about 33K tokens. That is half of
a 64K context, and about a minute of prompt processing on the first turn. Later turns reuse the
prompt cache. Fewer extensions, skills and MCP servers make it smaller.

**The decision model** never appears in `/model`. Pi calls it from `codemode` scripts. Turn that on
in `~/.pi/agent/settings.json`:

```json
"defaultTools": ["+codemode"]
```

Then run `ai-on decide` and ask Pi to use the local classifier. A script looks like this:

```js
const [kev] = await models.getAvailableOfType("classifier", "llama.cpp");
const result = await models.classify(kev, {
  state: { log: "error: missing semicolon on line 12" },
  questions: {
    passed: {
      type: "bool",
      instructions: "Did the build pass?",
      criteria: { true: "It passed", false: "It failed" },
    },
  },
});
return result.stopReason === "stop" ? result.answers : result.errorMessage;
```

Chat models are listed as classifiers too, so check `kev.id` when both models are loaded.
[S1-ENDPOINT.md](S1-ENDPOINT.md) has accuracy results for decision models, including Kev-4B.

## Check that it works offline

1. Turn Wi-Fi off and unplug any network cable.
2. Run `ai-on all`. The router runs with `--offline`, so it cannot fall back to a download.
3. Ask Qwen4 something in Pi, or run `offline/mac-setup.sh self-test` after `ai-off`.
4. Run `ai-off`, then `ai-status`. It should say `off`.
5. Check **System Settings → General → Login Items**: nothing from this setup should be listed.

## Troubleshooting

| Problem | What to do |
|---|---|
| `port 9931 is already in use` | Another program, such as the Llama desktop app, uses it. Quit it, or run install with `--port` |
| A model fails to load | Read `~/.local/share/m-bench-offline/router.log`. On 32 GB, close heavy apps or lower `AI_CTX` |
| `not fully downloaded` | Go online and run install again |
| `refs/main points to a revision that is not` on disk | See below |

### refs/main moved

The Hugging Face cache records the current revision of a model in `refs/main`. Other tools can
move it to a newer revision without downloading the files; `hf download --dry-run` does. The model is
still on disk, but llama.cpp cannot find it. Go online and run install again, or point the file
back at the revision you have:

```bash
cd ~/.cache/huggingface/hub/models--ggml-org--Kev-4B-GGUF
ls snapshots                              # the revision on disk
printf %s <that-revision> > refs/main
```

### Changing the model presets

`ai-on` writes `models.ini` each time it starts the router, so change `settings` or
`offline/ai.sh` instead. Keep the section names equal to the Hugging Face cache IDs, such as
`[ggml-org/Kev-4B-GGUF:Q4_K_M]`. With any other name, llama.cpp lists each model twice.

## Uninstall

```bash
offline/mac-setup.sh uninstall                    # keeps the models
offline/mac-setup.sh uninstall --delete-models    # asks, then deletes both model folders
```

llama.cpp stays installed; `brew uninstall llama.cpp` removes it.
