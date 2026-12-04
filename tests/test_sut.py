"""System-under-test provenance collection (issue #111).

The host probes themselves are best-effort and machine-dependent; these tests pin
pure parsers against captured output and the deterministic hash contract, so no
GPU or particular CPU topology is required.
"""

import copy
import json
import os
import tempfile
import time
import unittest
from types import SimpleNamespace
from pathlib import Path
from unittest import mock

from benchkit import fingerprint, report, serving, sut
from benchkit.suites import SUITES

FIXTURES = os.path.join(os.path.dirname(__file__), "fixtures", "sut")


def fixture(name):
    with open(os.path.join(FIXTURES, name), encoding="utf-8") as f:
        return f.read()


def minimal_snap(cpu_model="CPU A", engine_name="vllm"):
    return {
        "captured_at": "2026-01-01T00:00:00Z",
        "host": {
            "cpu": {"core_types": [{"model": cpu_model, "physical_cores": 8}]},
            "memory": {"ram_bytes": 1024},
            "gpus": [],
        },
        "os": {"distro": {"name": "Linux"}, "kernel": "6.8"},
        "serving_engine": {
            "name": engine_name,
            "version": "1.0",
            "launch": {"pid": 123, "argv": ["server", "--port", "8000"]},
        },
        "background": {"load_average": [9, 9, 9]},
    }


def minimal_sut(cpu_model="CPU A", engine_name="vllm"):
    return {
        "schema_version": sut.SUT_SCHEMA_VERSION,
        "start": minimal_snap(cpu_model, engine_name),
        "end": minimal_snap(cpu_model, engine_name),
        "background_samples": [{"captured_at": "x", "load_average": [8, 8, 8]}],
        "harness": {"name": "built-in loop", "suite_hash": "h"},
    }


def summary_with_sut(sut_block, digest, label="run"):
    return {
        "config": {
            "base_url": "http://host/v1",
            "model": "m",
            "label": label,
            "thinking": False,
            "max_tokens": 100,
            "samples": 1,
            "concurrency": 1,
        },
        "tasks": 1,
        "generations": 1,
        "pass_at_1": 1.0,
        "wall_seconds": 1.0,
        "by_task": {"t": 1.0},
        "by_difficulty": {"easy": 1.0, "medium": None, "hard": None},
        "suite_hash": "a" * 64,
        "schema_version": fingerprint.SCHEMA_VERSION,
        "sut": sut_block,
        "sut_hash": digest,
    }


class TestParsers(unittest.TestCase):
    def test_lscpu_hybrid_core_types_caches_and_numa(self):
        parsed = sut.parse_lscpu(fixture("lscpu.txt"))
        self.assertEqual(parsed["logical_cpus"], 20)
        self.assertEqual(parsed["physical_cores"], 20)
        self.assertEqual(
            [(t["model"], t["physical_cores"]) for t in parsed["core_types"]],
            [("Cortex-X925", 10), ("Cortex-A725", 10)],
        )
        self.assertEqual(parsed["frequency_mhz"], {"min": 338, "max": 3900})
        self.assertEqual(parsed["numa_nodes"], 1)
        self.assertEqual(parsed["caches"]["l3"]["bytes"], 24 * 1024**2)

    def test_os_release(self):
        parsed = sut.parse_os_release(fixture("os-release"))
        self.assertEqual(parsed["name"], "Ubuntu 24.04.3 LTS")
        self.assertEqual(parsed["id"], "ubuntu")
        self.assertEqual(parsed["version"], "24.04")

    def test_nvidia_query_csv_units_and_na(self):
        rows = sut.parse_nvidia_query_csv(fixture("nvidia-smi-query.csv"), sut._STATIC_GPU_FIELDS)
        self.assertEqual(rows[0]["name"], "NVIDIA GB10")
        self.assertEqual(rows[0]["memory.total"], 32768 * 1024**2)
        self.assertEqual(rows[0]["driver_version"], "580.173.02")
        self.assertEqual(rows[0]["clocks.max.sm"], 3003)
        self.assertIsNone(rows[0]["clocks.max.mem"])
        self.assertEqual(rows[0]["power.limit"], 100)

    def test_nvidia_smi_q(self):
        parsed = sut.parse_nvidia_smi_q(fixture("nvidia-smi-q.txt"))
        self.assertEqual(parsed["driver_version"], "580.173.02")
        self.assertEqual(parsed["cuda_version"], "13.0")
        self.assertEqual(parsed["gpus"][0]["model"], "NVIDIA GB10")

    def test_engine_versions(self):
        self.assertEqual(sut.parse_engine_version(fixture("vllm-version.txt")), "0.11.2")
        self.assertEqual(sut.parse_engine_version(fixture("ollama-version.txt")), "0.35.0")
        llama = fixture("llama-server-version.txt")
        self.assertEqual(sut.parse_engine_version(llama), "1.1.0-dev")
        self.assertEqual(sut._commit_from_version(llama), "72a780e")

    def test_quantization_prefers_the_exact_gguf_quant_tag(self):
        quant = sut._infer_quantization("", "", "/models/UD-Q4_K_XL/model-00001-of-00002.gguf")
        self.assertEqual(quant, "Q4_K_XL")

    def test_engine_process_classification_uses_executable_not_script_text(self):
        self.assertEqual(sut._engine_name(["/usr/bin/ollama", "serve"]), "ollama")
        self.assertEqual(sut._engine_name(["/opt/llama-server", "--port", "8080"]), "llama.cpp")
        self.assertEqual(
            sut._engine_name(["python", "-m", "vllm.entrypoints.openai.api_server"]), "vllm"
        )
        shell = ["bash", "-c", "echo document llama-server and vllm in a script"]
        self.assertIsNone(sut._engine_name(shell))

    def test_remote_endpoint_does_not_claim_a_local_engine_process(self):
        proc = {"name": "vllm", "pid": 1, "argv": ["vllm", "serve", "org/model", "--port", "8000"]}
        with mock.patch.object(sut, "_engine_processes", return_value=[proc]):
            selected, reason = sut._select_engine_process(
                "https://api.example.test/v1", "org/model"
            )
        self.assertIsNone(selected)
        self.assertIn("remote", reason)

    def test_unknown_endpoint_does_not_claim_a_local_engine_process(self):
        proc = {"name": "llama.cpp", "pid": 1, "argv": ["llama-server", "--port", "8080"]}
        with mock.patch.object(sut, "_engine_processes", return_value=[proc]):
            for base_url in (None, "(harness)"):
                selected, reason = sut._select_engine_process(base_url, "hosted/model")
                self.assertIsNone(selected)
                self.assertIn("not evidence", reason)

    def test_endpoint_json_error_does_not_hide_llama_props_metadata(self):
        def fake_http_json(url, timeout=1):
            if url.endswith("/version"):
                return {"error": {"message": "File Not Found"}}
            if url.endswith("/props"):
                return {
                    "build_info": "b1-72a780e",
                    "model_alias": "served-model",
                    "model_path": "/models/model.gguf",
                    "model_ftype": "Q4_K - Medium",
                }
            return None

        with mock.patch.object(sut, "_http_json", side_effect=fake_http_json):
            meta, reason = sut._endpoint_version("http://localhost:8080/v1")
        self.assertIsNone(reason)
        self.assertTrue(meta["url"].endswith("/props"))
        self.assertEqual(meta["commit"], "72a780e")
        self.assertEqual(meta["model_alias"], "served-model")
        self.assertIsNone(meta["version"])

    def test_endpoint_model_type_informs_quantization_when_process_is_hidden(self):
        endpoint_meta = {"version": None, "commit": "72a780e", "model_ftype": "Q4_K - Medium"}
        cfg = SimpleNamespace(
            base_url="http://localhost:8080/v1", model="served-model", serving_config=""
        )
        with (
            mock.patch.object(sut, "_select_engine_process", return_value=(None, "hidden")),
            mock.patch.object(sut, "_endpoint_version", return_value=(endpoint_meta, None)),
        ):
            engine = sut._collect_engine(cfg)
        self.assertEqual(engine["quantization"], "Q4_K")
        self.assertEqual(engine["image_digest_or_commit"], "72a780e")

    def test_unavailable_engine_sources_are_null_with_reasons(self):
        with (
            mock.patch.object(sut, "_engine_processes", return_value=[]),
            mock.patch.object(
                sut, "_endpoint_version", return_value=(None, "no endpoint metadata")
            ),
        ):
            engine = sut._collect_engine(None)
        unavailable = engine["_unavailable"]
        for key in (
            "name",
            "version",
            "image_digest_or_commit",
            "endpoint",
            "model_id",
            "quantization",
            "served_model_id",
            "serving_config",
        ):
            self.assertIsNone(engine[key])
            self.assertIn(key, unavailable)
        self.assertIn("sha256", engine["weights"]["_unavailable"])

    def test_missing_required_cpu_leaves_carry_reasons(self):
        parsed = {"frequency_mhz": {"min": None, "max": None}}
        sut._fill_missing(parsed["frequency_mhz"], {"min": "no min", "max": "no max"})
        self.assertIsNone(parsed["frequency_mhz"]["min"])
        self.assertEqual(parsed["frequency_mhz"]["_unavailable"]["min"], "no min")

    def test_no_gpu_probe_is_null_with_reason(self):
        with mock.patch.object(
            sut, "_query_gpu", side_effect=RuntimeError("nvidia-smi is not installed")
        ):
            gpus = sut._collect_gpus()
        self.assertIsNone(gpus["gpus"])
        self.assertIn("nvidia-smi", gpus["_unavailable"]["gpus"])

    def test_secret_launch_args_and_environment_values_are_redacted(self):
        argv = [
            "server",
            "--api-key",
            "secret-value",
            "--authorization=Bearer secret",
            "--port",
            "8000",
        ]
        redacted = sut._redact_cmdline(argv)
        self.assertNotIn("secret-value", " ".join(redacted))
        self.assertNotIn("Bearer secret", " ".join(redacted))
        env = sut._selective_env(
            {
                "HF_TOKEN": "hf-secret",
                "VLLM_CONFIG": '{"token":"nested-secret"}',
                "CUDA_VISIBLE_DEVICES": "0",
                "HOME": "/home/not-recorded",
            }
        )
        self.assertEqual(env["HF_TOKEN"], "<redacted>")
        self.assertEqual(env["VLLM_CONFIG"], "<redacted>")
        self.assertEqual(env["CUDA_VISIBLE_DEVICES"], "0")
        self.assertNotIn("HOME", env)

    def test_weights_metadata_hashes_all_gguf_shards(self):
        with tempfile.TemporaryDirectory() as d:
            one = os.path.join(d, "model-00001-of-00002.gguf")
            two = os.path.join(d, "model-00002-of-00002.gguf")
            Path(one).write_bytes(b"first")
            Path(two).write_bytes(b"second")
            with mock.patch.dict(os.environ, {"XDG_CACHE_HOME": os.path.join(d, "cache")}):
                meta = sut._weights_metadata(["server", "--model", one], {})
        self.assertEqual(len(meta["files"]), 2)
        self.assertIsNone(meta["sha256"])
        self.assertIn("sha256", meta["_unavailable"])
        self.assertEqual(len(meta["manifest_sha256"]), 64)
        self.assertEqual(meta["size_bytes"], len(b"first") + len(b"second"))

    def test_weights_metadata_reads_safetensors_index_and_revision(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d, "a.safetensors").write_bytes(b"a")
            Path(d, "b.safetensors").write_bytes(b"b")
            with open(os.path.join(d, "model.safetensors.index.json"), "w") as f:
                json.dump({"weight_map": {"x": "a.safetensors", "y": "b.safetensors"}}, f)
            with mock.patch.dict(os.environ, {"XDG_CACHE_HOME": os.path.join(d, "cache")}):
                meta = sut._weights_metadata(["server", "--model", d, "--revision", "abc123"], {})
        self.assertEqual(len(meta["files"]), 2)
        self.assertEqual(meta["hf_revision"], "abc123")
        self.assertEqual(len(meta["manifest_sha256"]), 64)

    def test_unreadable_weights_are_null_with_reason(self):
        meta = sut._weights_metadata(["server", "--model", "org/model"], {})
        self.assertIsNone(meta["sha256"])
        self.assertIn("sha256", meta["_unavailable"])
        self.assertIn("hf_revision", meta["_unavailable"])

    def test_launcher_metadata_extracts_model_unit_and_image_digest(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "start-qwen.sh")
            with open(path, "w") as f:
                f.write(
                    'MODEL_ID="org/model"\n'
                    'IMAGE="example/vllm@sha256:abcdef0123456789"\n'
                    'NAME="vllm-qwen"\n'
                )
            meta, reason = serving.launcher_metadata(path)
        self.assertIsNone(reason)
        self.assertEqual(meta["model_id"], "org/model")
        self.assertEqual(meta["systemd_unit"], "vllm-qwen")
        self.assertEqual(meta["image_digest"], "sha256:abcdef0123456789")


class TestHash(unittest.TestCase):
    def test_hash_ignores_dynamic_fields(self):
        a = minimal_sut()
        b = copy.deepcopy(a)
        b["start"]["captured_at"] = "later"
        b["start"]["background"]["load_average"] = [0, 0, 0]
        b["start"]["serving_engine"]["launch"]["pid"] = 999
        b["background_samples"] = []
        self.assertEqual(sut.sut_hash(a), sut.sut_hash(b))

    def test_hash_changes_on_hardware_or_engine(self):
        a = minimal_sut()
        hardware = copy.deepcopy(a)
        hardware["start"]["host"]["cpu"]["core_types"][0]["model"] = "CPU B"
        engine = copy.deepcopy(a)
        engine["end"]["serving_engine"]["version"] = "2.0"
        self.assertNotEqual(sut.sut_hash(a), sut.sut_hash(hardware))
        self.assertNotEqual(sut.sut_hash(a), sut.sut_hash(engine))

    def test_stable_across_key_order(self):
        a = minimal_sut()
        b = json.loads(json.dumps(a))
        self.assertEqual(sut.sut_hash(a), sut.sut_hash(b))

    def test_collection_samples_between_start_and_end(self):
        with (
            mock.patch.object(sut, "capture_snapshot", side_effect=lambda cfg=None: minimal_snap()),
            mock.patch.object(sut, "collect_background", return_value={"load_average": [0, 0, 0]}),
        ):
            collection = sut.SutCollection(interval=0.005)
            for _ in range(100):
                if collection.samples:
                    break
                time.sleep(0.005)
            block, digest = collection.finish("h" * 64)
        self.assertEqual(block["harness"]["suite_hash"], "h" * 64)
        self.assertIn("start", block)
        self.assertIn("end", block)
        self.assertTrue(collection.samples)
        self.assertEqual(digest, sut.sut_hash(block))


class TestStampAndReport(unittest.TestCase):
    def test_stamp_adds_sut_and_bumped_schema(self):
        block = minimal_sut()
        digest = sut.sut_hash(block)
        stamped = fingerprint.stamp(
            {"pass_at_1": 0.5}, SUITES["core16"][:1], dict(block, _sut_hash=digest)
        )
        self.assertEqual(stamped["schema_version"], 2)
        self.assertEqual(stamped["sut_hash"], digest)
        self.assertEqual(stamped["sut"]["schema_version"], sut.SUT_SCHEMA_VERSION)
        self.assertNotIn("_sut_hash", stamped["sut"])

    def test_report_renders_legacy_as_not_recorded(self):
        run = {
            "summary": summary_with_sut(minimal_sut(), "a" * 64),
            "results": [],
            "_path": "a.json",
        }
        del run["summary"]["sut"], run["summary"]["sut_hash"]
        md = report.build([run], title="t", group=False)
        self.assertIn("## System under test", md)
        self.assertIn("not recorded", md)
        self.assertIn("legacy rows cannot", md)

    def test_report_flags_hardware_or_engine_mismatch(self):
        a = minimal_sut()
        da = sut.sut_hash(a)
        b = minimal_sut(cpu_model="CPU B", engine_name="llama.cpp")
        db = sut.sut_hash(b)
        runs = [
            {"summary": summary_with_sut(a, da, "a"), "results": [], "_path": "a.json"},
            {"summary": summary_with_sut(b, db, "b"), "results": [], "_path": "b.json"},
        ]
        md = report.build(runs, title="t", group=False)
        self.assertIn("## System under test", md)
        self.assertIn("SUT mismatch", md)
        self.assertIn("hardware", md)
        self.assertIn("serving engine", md)

    def test_model_identity_change_alone_is_not_a_system_mismatch(self):
        def with_model(block, model, weights):
            for side in ("start", "end"):
                engine = block[side]["serving_engine"]
                engine["model_id"] = "stable-endpoint-alias"
                engine["weights"] = {"path": weights, "manifest_sha256": model}
                engine["launch"]["argv"] = [
                    "server",
                    "serve",
                    model,
                    "--model",
                    weights,
                    "--alias",
                    "stable-endpoint-alias",
                ]
                engine["launch"]["launcher"] = {"model_id": model, "sha256": model}
            return block

        a = with_model(minimal_sut(), "org/a", "/models/a.gguf")
        b = with_model(minimal_sut(), "org/b", "/models/b.gguf")
        da, db = sut.sut_hash(a), sut.sut_hash(b)
        self.assertNotEqual(da, db)
        runs = [
            {"summary": summary_with_sut(a, da, "a"), "results": [], "_path": "a.json"},
            {"summary": summary_with_sut(b, db, "b"), "results": [], "_path": "b.json"},
        ]
        md = report.build(runs, title="t", group=False)
        self.assertNotIn("SUT mismatch", md)
        self.assertIn("served-model or weights metadata", md)

    def test_pool_keeps_the_shared_sut_provenance(self):
        base = summary_with_sut(minimal_sut(), "a" * 64)
        runs = [
            {"summary": copy.deepcopy(base), "results": [], "_path": "a.json"},
            {"summary": copy.deepcopy(base), "results": [], "_path": "a.1.json"},
        ]
        pooled = report.pool(report.group_runs(runs)[0])["summary"]
        self.assertEqual(pooled["sut_hash"], "a" * 64)
        self.assertIsInstance(pooled["sut"], dict)

    def test_grouping_does_not_pool_different_sut_hashes(self):
        base = summary_with_sut(minimal_sut(), "a" * 64)
        other = summary_with_sut(minimal_sut(cpu_model="CPU B"), "b" * 64)
        runs = [
            {"summary": copy.deepcopy(base), "results": [], "_path": "a.json"},
            {"summary": copy.deepcopy(other), "results": [], "_path": "a.1.json"},
        ]
        self.assertEqual(len(report.group_runs(runs)), 2)


if __name__ == "__main__":
    unittest.main()
