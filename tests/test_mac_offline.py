"""The offline Mac setup (offline/*.sh) run end to end against fake tools.

Linux CI has no Metal, Homebrew or 34 GiB of models, so every tool that probes or
changes the machine is a shim. The fake llama-server is a real HTTP server with
the router endpoints that ai.sh uses, so ai-on and ai-off start and stop a real
process. What only a Mac can show is covered by `offline/mac-setup.sh self-test`.
"""

import os
import shutil
import socket
import stat
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SETUP = os.path.join(ROOT, "offline", "mac-setup.sh")
TIMEOUT = 60

QWEN = "models--ggml-org--Qwen4-35B-A3B-GGUF"
KEV = "models--ggml-org--Kev-4B-GGUF"
QWEN_ID = "ggml-org/Qwen4-35B-A3B-GGUF:Q4_K_M"
KEV_ID = "ggml-org/Kev-4B-GGUF:Q4_K_M"
QWEN_FILES = [f"Qwen4-35B-A3B-Q4_K_M-0000{i}-of-00003.gguf" for i in (1, 2, 3)]
KEV_FILES = ["Kev-4B-Q4_K_M.gguf"]

SHIMS = {
    "uname": 'echo "${FAKE_OS:-Darwin}"',
    "sw_vers": "echo 27.3.1",
    "sysctl": """case "$2" in
  hw.memsize) echo $((${FAKE_RAM_GIB:-32} * 1073741824)) ;;
  hw.optional.arm64) echo 1 ;;
  *) echo "Fake M1" ;;
esac""",
    "df": 'printf "head\\nfake 0 0 %s 0%% /\\n" $((${FAKE_FREE_GIB:-500} * 1048576))',
    "vm_stat": """echo "Mach Virtual Memory Statistics: (page size of 16384 bytes)"
echo "Pages wired down:                            196608." """,
    # Installing or upgrading brings the build to the supported one.
    "brew": """echo "brew $*" >> "$CALLS"
case "$1" in
  list) [ ! -f "$STATE/build" ] || echo "llama.cpp 1.0" ;;
  install|upgrade) echo 13368 > "$STATE/build" ;;
esac""",
    "llama": """echo "llama $*" >> "$CALLS"
case "$3" in
  *Qwen4*) repo=%s; files="%s" ;;
  *) repo=%s; files="%s" ;;
esac
mkdir -p "$LLAMA_CACHE/$repo/refs" "$LLAMA_CACHE/$repo/snapshots/new"
printf new > "$LLAMA_CACHE/$repo/refs/main"
for f in $files; do echo x > "$LLAMA_CACHE/$repo/snapshots/new/$f"; done"""
    % (QWEN, " ".join(QWEN_FILES), KEV, " ".join(KEV_FILES)),
    "launchctl": 'echo "launchctl $*" >> "$CALLS"',
    "hf": 'echo "hf $*" >> "$CALLS"; exit 99',
    "lsof": 'echo "n${FAKE_LISTEN:-127.0.0.1:1}"',
}

LLAMA_SERVER = '''#!/usr/bin/env python3
import json, os, sys
from http.server import BaseHTTPRequestHandler, HTTPServer
if "--version" in sys.argv:
    path = os.environ["STATE"] + "/build"
    print("version: 1.2.0 (build %s, commit x)" % open(path).read().strip())
    sys.exit()
with open(os.environ["CALLS"], "a") as f:
    f.write("llama-server " + " ".join(sys.argv[1:]) + "\\n")
opt = lambda name: sys.argv[sys.argv.index(name) + 1]
status = {line[1:-2]: "unloaded" for line in open(opt("--models-preset"))
          if line.startswith("[") and "/" in line}

class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args): pass
    def reply(self, body, code=200):
        data = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)
    def do_GET(self):
        self.reply({"data": [{"id": m, "status": {"value": s}} for m, s in status.items()]})
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        model = body["model"]
        if self.path == "/models/load":
            if status[model] != "unloaded":
                return self.reply({"error": "model is already running"}, 400)
            status[model] = os.environ.get("FAKE_AFTER_LOAD", "loaded")
        elif self.path.startswith("/models/unload"):
            status[model] = "unloaded"
        elif status[model] == "unloaded":
            return self.reply({"error": "model is not loaded"}, 400)
        else:
            status[model] = "loaded"
        self.reply({"answers": {"q": {"choice": os.environ.get("FAKE_CHOICE", "no")}},
                    "timings": {"predicted_n": 256, "predicted_per_second": 44.0,
                                "prompt_n": 4000, "prompt_per_second": 510.0}})

HTTPServer((opt("--host"), int(opt("--port"))), Handler).serve_forever()
'''


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class MacOfflineCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = os.path.realpath(tmp.name)
        self.prefix = os.path.join(self.tmp, "prefix")
        self.hub = os.path.join(self.tmp, "hub")
        self.calls_file = os.path.join(self.tmp, "calls")
        self.port = free_port()
        bin_dir = os.path.join(self.tmp, "shims")
        home = os.path.join(self.tmp, "home")
        for path in (bin_dir, home, self.hub):
            os.makedirs(path)
        for name, body in SHIMS.items():
            self.script(os.path.join(bin_dir, name), f"#!/bin/bash\n{body}\n")
        self.script(os.path.join(bin_dir, "llama-server"), LLAMA_SERVER)
        python_dir = os.path.join(self.tmp, "python")
        os.makedirs(python_dir)
        os.symlink(os.path.realpath(sys.executable), os.path.join(python_dir, "python3"))
        # Not the caller's PATH: a real brew, llama-server or hf must be unreachable.
        self.env = {
            "PATH": os.pathsep.join([bin_dir, python_dir, "/usr/bin", "/bin", "/usr/sbin"]),
            "HOME": home, "LLAMA_CACHE": self.hub, "CALLS": self.calls_file, "STATE": self.tmp,
        }
        self.set_build(13368)

    @staticmethod
    def script(path, text):
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        os.chmod(path, os.stat(path).st_mode | stat.S_IEXEC)

    def set_build(self, build):
        with open(os.path.join(self.tmp, "build"), "w", encoding="utf-8") as f:
            f.write(str(build))

    def add_model(self, repo, files, ref="rev1", snapshot="rev1"):
        folder = os.path.join(self.hub, repo, "snapshots", snapshot)
        os.makedirs(folder, exist_ok=True)
        os.makedirs(os.path.join(self.hub, repo, "refs"), exist_ok=True)
        with open(os.path.join(self.hub, repo, "refs", "main"), "w", encoding="utf-8") as f:
            f.write(ref)
        for name in files:
            with open(os.path.join(folder, name), "w", encoding="utf-8") as f:
                f.write("x")

    def add_models(self):
        self.add_model(QWEN, QWEN_FILES)
        self.add_model(KEV, KEV_FILES)

    def run_script(self, *argv, stdin="", **env):
        return subprocess.run(
            ["/bin/bash", *argv], env={**self.env, **env}, input=stdin,
            capture_output=True, text=True, timeout=TIMEOUT, check=False,
        )

    def setup_sh(self, *args, **kwargs):
        return self.run_script(SETUP, *args, "--prefix", self.prefix, **kwargs)

    def ai(self, name, *args, **env):
        return self.run_script(os.path.join(self.prefix, "bin", name), *args, **env)

    def install(self, *args, **env):
        proc = self.setup_sh("install", "--port", str(self.port), *args, **env)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.addCleanup(self.stop)
        return proc

    def stop(self):
        if os.path.exists(os.path.join(self.prefix, "bin", "ai-off")):
            self.ai("ai-off")

    def calls(self):
        if not os.path.exists(self.calls_file):
            return []
        with open(self.calls_file, encoding="utf-8") as f:
            return f.read().splitlines()

    def changes(self):
        """Calls that install, download or start something."""
        return [c for c in self.calls() if not c.startswith("brew list")]

    def tree(self, top):
        found = {}
        for folder, _dirs, files in os.walk(top):
            for name in files:
                path = os.path.join(folder, name)
                info = os.lstat(path)
                found[path] = (info.st_mtime_ns, info.st_size)
        return found

    def port_is_open(self):
        with socket.socket() as s:
            return s.connect_ex(("127.0.0.1", self.port)) == 0


class TestInstall(MacOfflineCase):
    def test_fresh_mac_gets_everything(self):
        os.remove(os.path.join(self.tmp, "build"))
        self.install()
        self.assertEqual(self.changes(), [
            "brew install llama.cpp",
            f"llama download -hf {QWEN_ID} --no-mmproj",
            f"llama download -hf {KEV_ID} --no-mmproj",
        ])
        for name in ("ai-on", "ai-off", "ai-status"):
            self.assertTrue(os.access(os.path.join(self.prefix, "bin", name), os.X_OK))
        self.assertFalse(self.port_is_open(), "install must not start the server")

    def test_old_llama_is_upgraded(self):
        self.add_models()
        self.set_build(11351)
        self.install()
        self.assertEqual(self.changes(), ["brew upgrade llama.cpp"])

    def test_second_run_changes_nothing(self):
        self.add_models()
        self.install()
        before = self.tree(self.tmp)
        proc = self.setup_sh("install")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("nothing changed", proc.stdout)
        self.assertEqual(self.changes(), [])
        self.assertEqual(before, self.tree(self.tmp))

    def test_second_run_keeps_edited_settings(self):
        self.add_models()
        self.install("--ctx", "32768")
        self.install()
        with open(os.path.join(self.prefix, "share/m-bench-offline/settings"), encoding="utf-8") as f:
            settings = f.read()
        self.assertIn("AI_CTX=32768\n", settings)
        self.assertIn(f"AI_PORT={self.port}\n", settings)

    def test_dry_run_changes_nothing(self):
        os.remove(os.path.join(self.tmp, "build"))
        before = self.tree(self.tmp)
        proc = self.setup_sh("install", "--dry-run")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        for step in ("brew install llama.cpp", f"llama download -hf {QWEN_ID}", "bin/ai-on"):
            self.assertIn(step, proc.stdout)
        self.assertEqual(self.changes(), [])
        self.assertFalse(os.path.exists(self.prefix))
        after = self.tree(self.tmp)
        after.pop(self.calls_file, None)
        self.assertEqual(before, after)

    def test_one_missing_shard_is_downloaded(self):
        self.add_model(QWEN, QWEN_FILES[:1])
        self.add_model(KEV, KEV_FILES)
        self.install()
        self.assertEqual(self.changes(), [f"llama download -hf {QWEN_ID} --no-mmproj"])

    def test_install_repairs_a_ref_without_files(self):
        """`set -e` plus pipefail used to end install here without a message."""
        self.add_model(QWEN, QWEN_FILES)
        for name, snapshot_files in (("moved", KEV_FILES), ("no files at all", None)):
            with self.subTest(name):
                shutil.rmtree(os.path.join(self.hub, KEV), ignore_errors=True)
                self.add_model(KEV, snapshot_files or [], ref="rev2")
                if snapshot_files is None:
                    shutil.rmtree(os.path.join(self.hub, KEV, "snapshots"))
                dry = self.setup_sh("install", "--dry-run")
                self.assertEqual(dry.returncode, 0, dry.stderr)
                self.install()
                self.assertEqual(self.changes(), [f"llama download -hf {KEV_ID} --no-mmproj"])
                os.remove(self.calls_file)

    def test_resume_counts_what_is_already_downloaded(self):
        self.add_model(QWEN, QWEN_FILES[:2])
        self.add_model(KEV, KEV_FILES)
        du = os.path.join(self.tmp, "shims", "du")
        self.script(du, f"#!/bin/bash\necho $((20 * 1048576)) {QWEN}\n")
        self.assertEqual(self.setup_sh("install", FAKE_FREE_GIB="20").returncode, 1)
        self.install(FAKE_FREE_GIB="24")

    def test_other_quants_are_not_download_progress(self):
        self.add_model(QWEN, ["Qwen4-35B-A3B-Q8_0-00001-of-00001.gguf"])
        self.add_model(KEV, KEV_FILES)
        self.script(os.path.join(self.tmp, "shims", "du"), "#!/bin/bash\necho $((40 * 1048576)) x\n")
        proc = self.setup_sh("install", "--dry-run")
        self.assertIn("download up to 31 GiB", proc.stdout)

    def test_second_run_keeps_the_model_folder(self):
        self.add_models()
        self.install()
        proc = self.setup_sh("install", LLAMA_CACHE=os.path.join(self.tmp, "elsewhere"))
        self.assertIn("nothing changed", proc.stdout)
        self.assertEqual(self.changes(), [])

    def test_prefix_spelling_does_not_matter(self):
        self.add_models()
        os.makedirs(self.prefix)
        alias = os.path.join(self.tmp, "alias")
        os.symlink(self.prefix, alias)
        self.assertEqual(self.run_script(SETUP, "install", "--prefix", alias + "//").returncode, 0)
        self.assertIn("nothing changed", self.setup_sh("install").stdout)
        self.assertEqual(self.setup_sh("uninstall").returncode, 0)
        self.assertEqual(os.listdir(os.path.join(self.prefix, "bin")), [])

    def test_refusals_happen_before_any_change(self):
        cases = {
            "small Mac": ({"FAKE_RAM_GIB": "16"}, "32 GB"),
            "not a Mac": ({"FAKE_OS": "Linux"}, "macOS"),
            "full disk": ({"FAKE_FREE_GIB": "20"}, "disk space"),
        }
        for name, (env, message) in cases.items():
            with self.subTest(name):
                proc = self.setup_sh("install", **env)
                self.assertEqual(proc.returncode, 1)
                self.assertIn(message, proc.stderr)
                self.assertEqual(self.changes(), [])
                self.assertFalse(os.path.exists(self.prefix))

    def test_force_overrides_the_memory_floor(self):
        self.add_models()
        self.assertIn("warning", self.install("--force", FAKE_RAM_GIB="16").stderr)

    def test_foreign_command_is_never_overwritten(self):
        foreign = os.path.join(self.prefix, "bin", "ai-on")
        os.makedirs(os.path.dirname(foreign))
        self.script(foreign, "mine")
        proc = self.setup_sh("install")
        self.assertEqual(proc.returncode, 1)
        self.assertIn("not from this setup", proc.stderr)
        self.assertEqual(self.changes(), [])
        self.setup_sh("uninstall")
        with open(foreign, encoding="utf-8") as f:
            self.assertEqual(f.read(), "mine")

    def test_context_follows_memory(self):
        self.add_models()
        for ram, ctx in (("32", "65536"), ("36", "65536"), ("48", "131072"), ("128", "131072")):
            with self.subTest(ram=ram):
                proc = self.setup_sh("install", "--dry-run", FAKE_RAM_GIB=ram)
                self.assertIn(f"context {ctx},", proc.stdout)

    def test_bad_arguments(self):
        for args in (["--bogus"], ["install", "--ctx"], ["install", "--ctx", "big"],
                     ["install", "uninstall"], ["self-test", "--dry-run"], []):
            with self.subTest(args=args):
                proc = self.run_script(SETUP, *args)
                self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
        self.assertEqual(self.run_script(SETUP, "--help").returncode, 0)


class TestCommands(MacOfflineCase):
    def setUp(self):
        super().setUp()
        self.add_models()
        self.install()

    def test_on_status_off(self):
        proc = self.ai("ai-on")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertTrue(self.port_is_open())
        server = [c for c in self.calls() if c.startswith("llama-server")][0]
        for flag in ("--host 127.0.0.1", "--offline", "--cors-origins localhost",
                     "--no-models-autoload"):
            self.assertIn(flag, server)
        self.assertEqual(self.ai("ai-on", "decide").returncode, 0)
        self.assertEqual(self.ai("ai-status").stdout.count(": loaded"), 2)
        self.assertIn("Kev-4B", self.ai("ai-off", "decide").stdout)
        self.assertEqual(self.ai("ai-status").stdout.count(": loaded"), 1)
        # A different AI_PORT must not make ai-off miss the running router.
        self.assertEqual(self.ai("ai-off", AI_PORT="1").returncode, 0)
        self.assertFalse(self.port_is_open())
        self.assertIn("offline AI: off", self.ai("ai-status").stdout)

    def test_off_finds_a_router_without_its_pid_file(self):
        self.ai("ai-on")
        os.remove(os.path.join(self.prefix, "share/m-bench-offline/router.pid"))
        self.assertEqual(self.ai("ai-off").returncode, 0)
        self.assertFalse(self.port_is_open())

    def test_sleeping_model_is_woken_by_a_request(self):
        """/models/load answers 400 for a sleeping model, so ai-on must not use it."""
        self.assertNotEqual(self.ai("ai-on", FAKE_AFTER_LOAD="sleeping").returncode, 0)
        for args in ([], ["decide"]):
            if args:
                self.ai("ai-on", *args)
            proc = self.ai("ai-on", *args)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn("waking up", proc.stdout)

    def test_port_in_use(self):
        with socket.socket() as other:
            other.bind(("127.0.0.1", self.port))
            other.listen()
            proc = self.ai("ai-on")
            self.assertEqual(proc.returncode, 1)
            self.assertIn("already in use", proc.stderr)

    def test_model_problems_are_named(self):
        self.add_model(KEV, [], ref="rev2")
        self.assertIn("refs/main", self.ai("ai-on", "decide").stderr)
        os.remove(os.path.join(self.hub, QWEN, "snapshots", "rev1", QWEN_FILES[1]))
        self.assertIn("not fully downloaded", self.ai("ai-on").stderr)
        self.assertFalse(self.port_is_open())

    def test_bad_number_is_refused_at_start(self):
        proc = self.ai("ai-on", AI_CTX="64K")
        self.assertEqual(proc.returncode, 1)
        self.assertIn("AI_CTX must be a whole number", proc.stderr)
        self.assertFalse(self.port_is_open())

    def test_both_models_warn_on_32_gb_only(self):
        self.assertIn("close heavy apps", self.ai("ai-on", "all").stderr)
        self.ai("ai-off")
        self.assertNotIn("close heavy apps", self.ai("ai-on", "all", FAKE_RAM_GIB="64").stderr)


class TestSelfTest(MacOfflineCase):
    def setUp(self):
        super().setUp()
        self.add_models()
        self.install()

    def test_pass(self):
        proc = self.setup_sh("self-test", "--all")
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("44.0 tok/s", proc.stdout)
        self.assertIn("3.0 GiB", proc.stdout)
        self.assertTrue(proc.stdout.endswith("PASSED\n"))
        self.assertFalse(self.port_is_open())
        self.assertFalse([c for c in self.calls() if "services" in c or "launchctl load" in c])

    def test_failures_are_reported_and_cleaned_up(self):
        cases = {
            "listens locally": {"FAKE_LISTEN": "*:9931"},
            "decision: answer": {"FAKE_CHOICE": "yes"},
        }
        for check, env in cases.items():
            with self.subTest(check):
                proc = self.setup_sh("self-test", **env)
                self.assertEqual(proc.returncode, 1)
                self.assertRegex(proc.stdout, f"FAIL .*{check}")
                self.assertFalse(self.port_is_open())

    def test_refuses_while_running(self):
        self.ai("ai-on")
        proc = self.setup_sh("self-test")
        self.assertIn("ai-off first", proc.stderr)
        self.assertTrue(self.port_is_open(), "a running session must be left alone")


class TestUninstall(MacOfflineCase):
    def setUp(self):
        super().setUp()
        self.add_models()
        self.install()

    def models_left(self):
        return sorted(os.listdir(self.hub))

    def test_stops_and_removes_commands_but_keeps_models(self):
        self.ai("ai-on")
        proc = self.setup_sh("uninstall")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertFalse(self.port_is_open())
        self.assertEqual(os.listdir(os.path.join(self.prefix, "bin")), [])
        self.assertFalse(os.path.exists(os.path.join(self.prefix, "share/m-bench-offline")))
        self.assertEqual(self.models_left(), [KEV, QWEN])

    def test_bad_settings_never_strand_a_running_router(self):
        self.ai("ai-on")
        settings = os.path.join(self.prefix, "share/m-bench-offline/settings")
        with open(settings, "a", encoding="utf-8") as f:
            f.write("AI_CTX=64K\n")
        proc = self.setup_sh("uninstall")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertFalse(self.port_is_open())

    def test_models_need_a_typed_yes(self):
        other = os.path.join(self.hub, "models--someone--else")
        os.makedirs(other)
        self.setup_sh("uninstall", "--delete-models", "--dry-run", "--yes")
        self.setup_sh("uninstall", "--delete-models", stdin="y\n")
        self.assertEqual(len(self.models_left()), 3)
        self.setup_sh("uninstall", "--delete-models", stdin="yes\n")
        self.assertEqual(self.models_left(), ["models--someone--else"])


if __name__ == "__main__":
    unittest.main()
