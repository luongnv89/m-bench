"""Best-effort provenance for the system under test (SUT).

Benchmark numbers are only reproducible when the machine, operating system,
serving engine and background load are recorded beside them.  This module
collects that evidence without making it a hard dependency of benchmarking:
every probe is best-effort, every unavailable field is present as ``None`` and
its parent carries the reason in ``_unavailable``.

The schema is deliberately plain JSON.  A snapshot is taken at the start and
end of every run, with lightweight background samples in between; ``sut_hash``
covers the stable hardware/OS/engine fields and excludes timestamps, process
ids and the measured background load.
"""

import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import threading
import urllib.request
from datetime import datetime, timezone
from importlib import metadata
from urllib.parse import urlparse

SUT_SCHEMA_VERSION = 1

_SECRET_RE = re.compile(
    r"(?i)(token|secret|password|passwd|credential|api[_-]?key|authorization|bearer)"
)
_STATIC_GPU_FIELDS = (
    "name",
    "memory.total",
    "driver_version",
    "clocks.max.sm",
    "clocks.max.mem",
    "power.limit",
)
_DYNAMIC_GPU_FIELDS = (
    "utilization.gpu",
    "utilization.memory",
    "temperature.gpu",
    "clocks.sm",
    "clocks.mem",
    "power.draw",
)
_THROTTLE_GPU_FIELD = "clocks_event_reasons.active"
_MODEL_HASH_CACHE = {}


def utcnow():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _missing(mapping, key, reason):
    """Record a null field and its reason side by side."""
    mapping[key] = None
    mapping.setdefault("_unavailable", {})[key] = reason


def _fill_missing(mapping, requirements):
    """Give every unknown required leaf an explicit reason once.

    Empty lists/dicts mean *unknown* at probe boundaries here, not a proved
    empty machine property; they are therefore normalised to null plus reason.
    A real zero or a measured empty process list is left untouched.
    """
    unavailable = mapping.setdefault("_unavailable", {})
    for key, reason in requirements.items():
        if key in unavailable:
            continue
        if mapping.get(key) is None or mapping.get(key) == {}:
            mapping[key] = None
            unavailable[key] = reason
    if not unavailable:
        mapping.pop("_unavailable", None)


def _run(argv, timeout=2):
    """Run a local probe, returning stdout or raising a concise exception."""
    p = subprocess.run(
        argv,
        capture_output=True,
        text=True,
        timeout=timeout,
        errors="replace",
        check=False,
    )
    if p.returncode != 0:
        detail = (p.stderr or p.stdout or "probe failed").strip().splitlines()
        raise RuntimeError(detail[-1] if detail else "probe failed")
    # Several serving engines print --version on stderr while keeping stdout empty.
    return p.stdout if p.stdout else p.stderr


def _read(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.read()
    except (OSError, UnicodeError):
        return None


def _num(text):
    if text is None:
        return None
    s = str(text).strip().replace(",", "")
    if not s or s.upper() in ("N/A", "NA", "NONE"):
        return None
    m = re.search(r"[-+]?\d+(?:\.\d+)?", s)
    if not m:
        return None
    v = float(m.group(0))
    return int(v) if v.is_integer() else v


def _size_bytes(text):
    if text is None:
        return None
    s = str(text).strip()
    m = re.match(r"([-+]?\d+(?:\.\d+)?)\s*([KMGT]i?B|B)?", s, re.IGNORECASE)
    if not m:
        return _num(s)
    v = float(m.group(1))
    unit = (m.group(2) or "B").lower()
    scale = {
        "b": 1,
        "kb": 1000,
        "mb": 1000**2,
        "gb": 1000**3,
        "tb": 1000**4,
        "kib": 1024,
        "mib": 1024**2,
        "gib": 1024**3,
        "tib": 1024**4,
    }[unit]
    return int(v * scale)


def parse_key_values(text, sep=":"):
    """Parse command output of repeated ``key: value`` lines.

    Values are lists because hybrid-CPU ``lscpu`` output legitimately repeats
    keys such as ``Model name`` once per core type.
    """
    out = {}
    for line in (text or "").splitlines():
        if sep not in line:
            continue
        key, value = line.split(sep, 1)
        key, value = key.strip(), value.strip()
        if key:
            out.setdefault(key, []).append(value)
    return out


def parse_lscpu(text):
    """Parse human-readable ``lscpu`` output into the host CPU schema."""
    kv = parse_key_values(text)

    def first(key):
        vals = kv.get(key) or []
        return vals[0] if vals else None

    core_types = []
    models = kv.get("Model name") or []
    per_socket = kv.get("Core(s) per socket") or []
    sockets = kv.get("Socket(s)") or []
    max_mhz = kv.get("CPU max MHz") or []
    min_mhz = kv.get("CPU min MHz") or []
    for i, model in enumerate(models):
        cores = (_num(per_socket[i]) if i < len(per_socket) else None) or 0
        socks = (_num(sockets[i]) if i < len(sockets) else None) or 0
        core_types.append(
            {
                "model": model,
                "physical_cores": int(cores * socks) if cores and socks else None,
                "frequency_mhz": {
                    "min": _num(min_mhz[i]) if i < len(min_mhz) else None,
                    "max": _num(max_mhz[i]) if i < len(max_mhz) else None,
                },
            }
        )
    caches = {}
    for key in ("L1d cache", "L1i cache", "L2 cache", "L3 cache"):
        val = first(key)
        if val:
            caches[key.split()[0].lower()] = {
                "description": val,
                "bytes": _size_bytes(val.split("(")[0].strip()),
            }
    return {
        "architecture": first("Architecture"),
        "vendor": first("Vendor ID"),
        "logical_cpus": _num(first("CPU(s)")),
        "threads_per_core": _num(first("Thread(s) per core")),
        "physical_cores": sum(t["physical_cores"] or 0 for t in core_types) or None,
        "core_types": core_types,
        "frequency_mhz": {
            "min": min((_num(v) for v in min_mhz if _num(v) is not None), default=None),
            "max": max((_num(v) for v in max_mhz if _num(v) is not None), default=None),
        },
        "caches": caches,
        "numa_nodes": _num(first("NUMA node(s)")),
    }


def parse_os_release(text):
    """Parse ``/etc/os-release`` into a small distribution identity dict."""
    vals = {}
    for line in (text or "").splitlines():
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        vals[k] = v.strip().strip('"')
    return {
        "name": vals.get("PRETTY_NAME") or vals.get("NAME"),
        "id": vals.get("ID"),
        "version": vals.get("VERSION_ID"),
    }


def parse_nvidia_query_csv(text, fields):
    """Parse one ``nvidia-smi --query-gpu`` CSV block.

    Numeric fields are converted, ``[N/A]`` becomes ``None``, and memory sizes
    are normalised to bytes when the unit is present.  This parser intentionally
    accepts missing trailing columns because supported query fields vary by
    driver and GPU generation.
    """
    rows = []
    for line in (text or "").splitlines():
        if not line.strip():
            continue
        parts = [p.strip() for p in line.split(",")]
        row = {}
        for i, field in enumerate(fields):
            raw = parts[i] if i < len(parts) else None
            val = None if raw is None or "N/A" in raw else raw
            if val is not None:
                if field.startswith("memory.") or field == "used_memory":
                    val = _size_bytes(val)
                elif field == "clocks_event_reasons.active":
                    pass
                elif field.startswith(("utilization.", "temperature.", "clocks.", "power.")):
                    val = _num(val)
            row[field] = val
        rows.append(row)
    return rows


def parse_nvidia_smi_q(text):
    """Extract global driver/CUDA versions and GPU names from ``nvidia-smi -q``."""
    info = {"driver_version": None, "cuda_version": None, "gpus": []}
    current = None
    for line in (text or "").splitlines():
        if line.startswith("Driver Version"):
            info["driver_version"] = line.split(":", 1)[1].strip()
        elif line.startswith("CUDA Version"):
            info["cuda_version"] = line.split(":", 1)[1].strip()
        elif re.match(r"^GPU\s+", line):
            current = {"index": len(info["gpus"]), "model": None}
            info["gpus"].append(current)
        elif current is not None and re.match(r"^\s+Product Name\s+:", line):
            current["model"] = line.split(":", 1)[1].strip()
    return info


def parse_engine_version(text):
    """Best-effort version extraction from common serving-engine version output."""
    if not text:
        return None
    patterns = (
        r"vllm\s+(?:version\s+)?([0-9][\w.+-]*)",
        r"llama(?:\.cpp)?(?:\s+server)?\s+version[:\s]+([0-9][\w.+-]*)",
        r"ollama\s+version\s+(?:is\s+)?([0-9][\w.+-]*)",
        r"version[:\s]+([0-9][\w.+-]*)",
    )
    for pat in patterns:
        m = re.search(pat, text, re.IGNORECASE)
        if m:
            return m.group(1)
    return None


def _weights_cache_path():
    root = os.environ.get("XDG_CACHE_HOME") or os.path.join(os.path.expanduser("~"), ".cache")
    return os.path.join(root, "m-bench", "weights-sha256.json")


def _read_weights_cache():
    try:
        with open(_weights_cache_path(), encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def _write_weights_cache(cache):
    path = _weights_cache_path()
    tmp = path + ".tmp"
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(cache, f, sort_keys=True)
        os.replace(tmp, path)
    except OSError:
        pass  # provenance caching is an optimisation, never a benchmark failure


def _sha256_file(path, limit=100 * 1024**3):
    try:
        st = os.stat(path)
    except OSError:
        return None, "weights file is not readable"
    key = f"{path}:{st.st_size}:{int(st.st_mtime_ns)}"
    if key in _MODEL_HASH_CACHE:
        return _MODEL_HASH_CACHE[key]
    disk_cache = _read_weights_cache()
    if key in disk_cache:
        result = (disk_cache[key], None)
        _MODEL_HASH_CACHE[key] = result
        return result
    if st.st_size > limit:
        return None, f"weights file is larger than the {limit}-byte hash ceiling"
    h = hashlib.sha256()
    try:
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(1024 * 1024), b""):
                h.update(chunk)
    except OSError as e:
        return None, f"weights file could not be hashed: {e}"
    result = (h.hexdigest(), None)
    _MODEL_HASH_CACHE[key] = result
    disk_cache[key] = result[0]
    # Bound the cache: benchmark machines accumulate many model files over time.
    for old_key in sorted(disk_cache)[:-32]:
        disk_cache.pop(old_key, None)
    _write_weights_cache(disk_cache)
    return result


def _governor():
    base = "/sys/devices/system/cpu"
    vals = set()
    try:
        for name in os.listdir(base):
            p = os.path.join(base, name, "cpufreq", "scaling_governor")
            if os.path.exists(p):
                v = (_read(p) or "").strip()
                if v:
                    vals.add(v)
    except OSError:
        pass
    return sorted(vals)


def _meminfo():
    vals = {}
    for line in (_read("/proc/meminfo") or "").splitlines():
        parts = line.split()
        if len(parts) >= 2:
            vals[parts[0].rstrip(":")] = int(parts[1]) * 1024
    raw_huge = _read("/proc/sys/vm/nr_hugepages")
    huge_count = _num(raw_huge.strip()) if raw_huge is not None else None
    huge_size = vals.get("Hugepagesize")
    hugepages = {
        "count": int(huge_count) if huge_count is not None else None,
        "page_size_bytes": huge_size,
        "bytes": int(huge_count) * huge_size if huge_count is not None and huge_size else None,
    }
    _fill_missing(
        hugepages,
        {
            "count": "hugepage count is not exposed by this operating system",
            "page_size_bytes": "hugepage size is not exposed by this operating system",
            "bytes": "hugepage accounting is not exposed by this operating system",
        },
    )
    return {
        "ram_bytes": vals.get("MemTotal"),
        "swap_bytes": vals.get("SwapTotal"),
        "hugepages": hugepages,
    }


def _collect_cpu():
    cpu = {
        "architecture": platform.machine() or None,
        "vendor": None,
        "logical_cpus": os.cpu_count(),
        "threads_per_core": None,
        "physical_cores": None,
        "core_types": [],
        "frequency_mhz": {"min": None, "max": None},
        "governor": _governor() or None,
        "caches": {},
        "numa_nodes": None,
    }
    if shutil.which("lscpu"):
        try:
            parsed = parse_lscpu(_run(["lscpu"]))
            for key, value in parsed.items():
                if value not in (None, [], {}):
                    cpu[key] = value
        except Exception as e:  # noqa: BLE001 — probing must never fail a run
            cpu.setdefault("_unavailable", {})["lscpu"] = str(e)
    else:
        cpu.setdefault("_unavailable", {})["lscpu"] = "lscpu is not installed"
    for key in ("vendor", "physical_cores", "numa_nodes"):
        if cpu.get(key) is None:
            _missing(cpu, key, "not exposed by the available CPU probes")
    if not cpu.get("core_types"):
        cpu["core_types"] = None
        cpu.setdefault("_unavailable", {})["core_types"] = (
            "per-core-type topology is not exposed by lscpu"
        )
    _fill_missing(
        cpu,
        {
            "logical_cpus": "the operating system did not report a logical CPU count",
            "threads_per_core": "SMT topology is not exposed by the available CPU probes",
            "governor": "cpufreq governor is not exposed",
            "caches": "cache sizes are not exposed by the available CPU probes",
        },
    )
    _fill_missing(
        cpu["frequency_mhz"],
        {
            "min": "minimum CPU frequency is not exposed by the available probes",
            "max": "maximum CPU frequency is not exposed by the available probes",
        },
    )
    return cpu


def _query_gpu(fields):
    if not shutil.which("nvidia-smi"):
        raise RuntimeError("nvidia-smi is not installed")
    return parse_nvidia_query_csv(
        _run(
            [
                "nvidia-smi",
                f"--query-gpu={','.join(fields)}",
                "--format=csv,noheader",
            ],
            timeout=3,
        ),
        fields,
    )


def _collect_gpus():
    try:
        rows = _query_gpu(_STATIC_GPU_FIELDS)
    except Exception as e:  # noqa: BLE001
        return {"gpus": None, "_unavailable": {"gpus": str(e)}}
    try:
        qinfo = parse_nvidia_smi_q(_run(["nvidia-smi", "-q"], timeout=3))
    except Exception:  # noqa: BLE001
        qinfo = {"driver_version": None, "cuda_version": None, "gpus": []}
    gpus = []
    for i, row in enumerate(rows):
        qgpu = qinfo.get("gpus", [{}])[i] if i < len(qinfo.get("gpus", [])) else {}
        gpu = {
            "index": i,
            "model": row.get("name") or qgpu.get("model"),
            "vram_bytes": row.get("memory.total"),
            "driver_version": row.get("driver_version") or qinfo.get("driver_version"),
            "cuda_version": qinfo.get("cuda_version"),
            "clocks_mhz": {
                "sm_max": row.get("clocks.max.sm"),
                "memory_max": row.get("clocks.max.mem"),
            },
            "power_limit_w": row.get("power.limit"),
        }
        for key in ("model", "vram_bytes", "driver_version", "cuda_version", "power_limit_w"):
            if gpu.get(key) is None:
                _missing(gpu, key, "not exposed by nvidia-smi on this GPU or driver")
        _fill_missing(
            gpu["clocks_mhz"],
            {
                "sm_max": "maximum SM clock is not exposed by nvidia-smi on this GPU or driver",
                "memory_max": "maximum memory clock is not exposed by nvidia-smi on this GPU or driver",
            },
        )
        gpus.append(gpu)
    return {"gpus": gpus}


def _collect_host():
    host = {
        "architecture": platform.machine() or None,
        "cpu": _collect_cpu(),
        "memory": _meminfo(),
    }
    host.update(_collect_gpus())
    for key in ("ram_bytes", "swap_bytes"):
        if host["memory"].get(key) is None:
            _missing(host["memory"], key, "operating-system memory accounting is unavailable")
    return host


def _collect_os():
    distro = {"name": None, "id": None, "version": None}
    osrel = _read("/etc/os-release")
    if osrel:
        distro = parse_os_release(osrel)
    runtime = None
    if os.environ.get("container"):
        runtime = os.environ["container"]
    elif os.path.exists("/.dockerenv"):
        runtime = "docker"
    elif os.path.exists("/run/.containerenv"):
        runtime = "podman"
    else:
        cgroup = (_read("/proc/1/cgroup") or "").lower()
        if "kubepods" in cgroup:
            runtime = "kubernetes"
        elif "containerd" in cgroup:
            runtime = "containerd"
        elif "docker" in cgroup:
            runtime = "docker"
    out = {
        "system": platform.system(),
        "distro": distro,
        "kernel": platform.release(),
        "kernel_version": platform.version(),
        "kernel_cmdline": (_read("/proc/cmdline") or "").strip() or None,
        "container_runtime": runtime,
        "python": {
            "version": platform.python_version(),
            "implementation": platform.python_implementation(),
            "executable": sys.executable,
        },
    }
    if not out["kernel_cmdline"]:
        _missing(
            out,
            "kernel_cmdline",
            "/proc/cmdline is not readable or not exposed on this operating system",
        )
    if not out["container_runtime"]:
        # Null is meaningful here on bare metal as well as in an unidentified
        # container; it is a fact about the namespace, not a missing probe.
        out["container_runtime"] = None
    _fill_missing(
        out["distro"],
        {
            "name": "no os-release or platform distribution identity is available",
            "id": "no os-release distribution id is available",
            "version": "no os-release distribution version is available",
        },
    )
    _fill_missing(out, {"kernel": "the operating-system kernel release is unavailable"})
    return out


def _redact_cmdline(argv):
    out = []
    redact_next = False
    for arg in argv:
        if redact_next:
            out.append("<redacted>")
            redact_next = False
        elif _SECRET_RE.search(arg):
            if "=" in arg:
                out.append(arg.split("=", 1)[0] + "=<redacted>")
            else:
                out.append(arg)
                redact_next = True
        else:
            out.append(arg)
    return out


def _scan_processes():
    procs = []
    proc = "/proc"
    if os.path.isdir(proc):
        try:
            entries = os.listdir(proc)
        except OSError:
            entries = []
        for pid in entries:
            if not pid.isdigit():
                continue
            raw = None
            try:
                with open(os.path.join(proc, pid, "cmdline"), "rb") as f:
                    raw = f.read()
            except (OSError, PermissionError):
                continue
            if not raw:
                continue
            argv = [x.decode("utf-8", "replace") for x in raw.split(b"\0") if x]
            if argv:
                procs.append({"pid": int(pid), "argv": argv})
        return procs
    if shutil.which("ps"):
        try:
            for line in _run(["ps", "-eo", "pid=,args="], timeout=2).splitlines():
                parts = line.strip().split(None, 1)
                if len(parts) == 2 and parts[0].isdigit():
                    procs.append({"pid": int(parts[0]), "argv": parts[1].split()})
        except Exception:  # noqa: BLE001, S110
            pass
    return procs


def _engine_name(argv):
    """Classify a process by its executable/module, never by incidental text.

    Scanning the whole command line matches the very shell that is running the
    collector whenever a script or documentation string mentions ``vllm`` or
    ``llama-server``.  Only the executable, a Python ``-m`` module or the first
    script argument are evidence of an engine.
    """
    if not argv:
        return None
    base = os.path.basename(argv[0]).lower()
    rest = [os.path.basename(a).lower() for a in argv[1:3]]
    if base.startswith("llama-server"):
        return "llama.cpp"
    if base == "ollama" and "serve" in [a.lower() for a in argv[1:]]:
        return "ollama"
    if base in ("lm-studio", "lmstudio", "lms"):
        return "lm-studio"
    if base == "vllm" or (rest and rest[0] == "vllm"):
        return "vllm"
    for i, arg in enumerate(argv[:-1]):
        if arg == "-m" and argv[i + 1].lower().startswith("vllm"):
            return "vllm"
    return None


def _engine_processes():
    out = []
    for proc in _scan_processes():
        name = _engine_name(proc["argv"])
        if name:
            out.append({"name": name, **proc})
    return out


def _process_containerised(pid):
    """Best-effort Linux check for a process whose root filesystem is a container's."""
    if pid is None:
        return False
    try:
        ours = os.stat("/proc/self/ns/mnt")
        theirs = os.stat(f"/proc/{int(pid)}/ns/mnt")
        return (ours.st_dev, ours.st_ino) != (theirs.st_dev, theirs.st_ino)
    except (OSError, ValueError):
        try:
            return os.readlink(f"/proc/{int(pid)}/root") != "/"
        except (OSError, ValueError):
            return False


def _engine_binary_sha256(proc):
    """Hash a native serving binary; Python launchers are not engine builds."""
    if not proc or not proc.get("argv"):
        return None, "no serving-engine executable was identified"
    if proc.get("name") == "vllm":
        return None, "vLLM is Python-managed; the interpreter hash is not the engine build"
    if _process_containerised(proc.get("pid")):
        return (
            None,
            "the serving binary lives in a container filesystem; use the image digest instead",
        )
    path = proc["argv"][0]
    if not os.path.isfile(path):
        return None, "the serving-engine executable path is not readable"
    digest, reason = _sha256_file(path, limit=2 * 1024**3)
    return digest, reason


def _endpoint_port(base_url):
    try:
        p = urlparse(base_url or "")
        return p.port or (443 if p.scheme == "https" else 80 if p.scheme == "http" else None)
    except ValueError:
        return None


def _local_endpoint(base_url):
    """Whether an OpenAI base URL is expected to have a visible local process.

    An absent or harness-indirect endpoint is *unknown*, not local: guessing
    there would attribute a hosted harness model to whatever engine happens to
    be running on this machine.
    """
    if not base_url or base_url == "(harness)":
        return False
    try:
        host = (urlparse(base_url).hostname or "").lower()
    except ValueError:
        return False
    if host in ("localhost", "localhost.localdomain", "::1"):
        return True
    if host.startswith("127."):
        return True
    return host in (platform.node().lower(), os.environ.get("HOSTNAME", "").lower())


def _select_engine_process(base_url, model_id=None):
    procs = _engine_processes()
    if not procs:
        return None, "no vLLM, llama.cpp, ollama or LM Studio process is visible"
    if not base_url or base_url == "(harness)":
        return (
            None,
            "the endpoint is indirect or was not recorded, so local serving-engine "
            "processes are not evidence",
        )
    if not _local_endpoint(base_url):
        return None, "the endpoint is remote, so local serving-engine processes are not evidence"
    port = _endpoint_port(base_url)
    if model_id:
        aliased = [
            p for p in procs if any(model_id == a or a.endswith("=" + model_id) for a in p["argv"])
        ]
        if len(aliased) == 1:
            return aliased[0], None
    if port is not None:
        port_re = re.compile(rf"(?::|\b){re.escape(str(port))}\b")
        for p in procs:
            if any(port_re.search(a) for a in p["argv"]):
                return p, None
    defaults = {"vllm": 8000, "llama.cpp": 8080, "ollama": 11434, "lm-studio": 1234}
    if port is not None:
        implicit = [p for p in procs if defaults.get(p["name"]) == port]
        if len(implicit) == 1:
            return implicit[0], None
    if len(procs) == 1 and _local_endpoint(base_url):
        return procs[0], None
    names = ", ".join(sorted({p["name"] for p in procs}))
    return None, f"several serving engines are visible ({names}) and none matches the endpoint port"


def _commit_from_version(text):
    m = re.search(r"\bcommit\s+([0-9a-f]{7,40})\b", text or "", re.IGNORECASE)
    return m.group(1) if m else None


def _version_probe(proc):
    if not proc or not proc.get("argv"):
        return None, "no serving-engine process was identified", None
    if _process_containerised(proc.get("pid")):
        return (
            None,
            "the serving process lives in a container; no safe host-local version probe exists",
            None,
        )
    binary = proc["argv"][0]
    candidates = []
    if proc["name"] == "vllm":
        candidates = [[binary, "--version"], ["python", "-m", "vllm", "--version"]]
    elif proc["name"] in ("llama.cpp", "ollama", "lm-studio"):
        candidates = [[binary, "--version"], [binary, "version"]]
    for argv in candidates:
        if not shutil.which(argv[0]) and not os.path.exists(argv[0]):
            continue
        try:
            text = _run(argv, timeout=3).strip()
            version = parse_engine_version(text)
            if version:
                return version, None, _commit_from_version(text)
        except Exception:  # noqa: BLE001, S112
            continue
    return None, "the engine did not answer a local --version probe", None


def _http_json(url, timeout=1):
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:
            return json.loads(r.read(65536).decode("utf-8", "replace"))
    except Exception:  # noqa: BLE001
        return None


def _endpoint_version(base_url):
    if not base_url or base_url == "(harness)":
        return None, "the endpoint is indirect or was not recorded"
    root = base_url.rstrip("/")
    roots = [root.removesuffix("/v1"), root]
    best = None
    for base in roots:
        for path in ("/version", "/props"):
            data = _http_json(base + path)
            if not isinstance(data, dict):
                continue
            build_info = data.get("build_info")
            commit = data.get("commit") or data.get("git_commit")
            if not commit and isinstance(build_info, str):
                # llama.cpp exposes build_info such as "b1-72a780e" on /props.
                m = re.search(
                    r"(?:^|[^0-9a-f])(?:b\d+-)?([0-9a-f]{7,40})(?:$|[^0-9a-f])",
                    build_info,
                    re.IGNORECASE,
                )
                commit = m.group(1) if m else None
            version = (
                data.get("version")
                or data.get("build")
                or (data.get("version_info") or {}).get("version")
            )
            meta = {"url": base + path, "version": version, "commit": commit}
            for key in ("build_info", "model_alias", "model_path", "model_ftype"):
                if data.get(key) is not None:
                    meta[key] = data[key]
            # An OpenAI-style JSON error is also a dict. Treat it as the miss it
            # is and keep looking for real metadata instead of stopping early.
            if version or commit:
                return meta, None
            if best is None and any(
                data.get(key) is not None
                for key in ("build_info", "model_alias", "model_path", "model_ftype")
            ):
                best = meta
    if best is not None:
        return best, None
    return None, "the endpoint exposes no supported /version or /props metadata"


def _selective_env(environ=None):
    """The engine-shaping environment, redacted; never the process's whole env."""
    environ = os.environ if environ is None else environ
    prefixes = (
        "CUDA_",
        "NVIDIA_",
        "VLLM_",
        "HF_",
        "OLLAMA_",
        "LLAMA_",
        "GGML_",
        "HIP_",
        "ROCR_",
        "SYCL_",
        "ONEAPI_",
        "CUTE_DSL",
        "TORCH",
        "FLASHINFER",
        "TRITON",
        "TRANSFORMERS_",
    )
    exact = {"LD_LIBRARY_PATH", "LD_PRELOAD"}
    out = {}
    for key in sorted(environ):
        if key not in exact and not key.startswith(prefixes):
            continue
        out[key] = (
            "<redacted>"
            if _SECRET_RE.search(key) or _SECRET_RE.search(environ[key])
            else environ[key]
        )
    return out


def _process_env(pid):
    """Read a local process's environment as a dict, or None when inaccessible."""
    if pid is None:
        return None
    try:
        with open(f"/proc/{int(pid)}/environ", "rb") as f:
            raw = f.read()
    except (OSError, PermissionError, ValueError):
        return None
    out = {}
    for item in raw.split(b"\0"):
        if b"=" not in item:
            continue
        key, value = item.split(b"=", 1)
        out[key.decode("utf-8", "replace")] = value.decode("utf-8", "replace")
    return out


def _launcher_metadata():
    try:
        from .serving import launcher_metadata

        return launcher_metadata()
    except Exception as e:  # noqa: BLE001 — launcher provenance is best-effort
        return None, f"the m-bench vLLM launcher metadata is unavailable: {e}"


def _systemd_active(unit):
    """Whether a user systemd unit is active; None when systemd cannot say."""
    if not unit:
        return None, "the launcher does not declare a systemd unit"
    if not shutil.which("systemctl"):
        return None, "systemctl is not installed"
    try:
        p = subprocess.run(
            ["systemctl", "--user", "is-active", unit],
            capture_output=True,
            text=True,
            timeout=2,
            check=False,
        )
        state = (p.stdout or p.stderr or "").strip()
        if state in ("active", "inactive", "failed", "activating", "deactivating"):
            return state == "active", None
        return None, state or f"systemctl exited {p.returncode}"
    except Exception as e:  # noqa: BLE001
        return None, str(e)


def _infer_quantization(*values):
    """Infer quantisation, preferring a real quant tag over the GGUF container."""
    text = " ".join(v for v in values if v)
    if not text:
        return None
    # ``GGUF`` often appears in a directory name before the actual ``Q4_K_XL``
    # tag; scan quant tags first and use the container format only as fallback.
    quant_tags = (
        r"(?i)\b(NVFP4|MXFP4|FP8|FP4|BF16|FP16|INT8|INT4|AWQ|GPTQ|[IT]?Q[0-9](?:_[A-Z0-9]+)*)\b"
    )
    m = re.search(quant_tags, text)
    if m:
        return m.group(1).upper()
    m = re.search(r"(?i)\bGGUF\b", text)
    return "GGUF" if m else None


def _weight_candidates(argv):
    candidates = []
    for i, arg in enumerate(argv or []):
        if arg in ("--model", "--model-path", "-m") and i + 1 < len(argv):
            candidates.append(argv[i + 1])
        elif arg.startswith("--model="):
            candidates.append(arg.split("=", 1)[1])
        elif arg.endswith((".gguf", ".safetensors")) and os.path.exists(arg):
            candidates.append(arg)
    return candidates


def _revision_from_args(argv, environ=None):
    environ = os.environ if environ is None else environ
    for i, arg in enumerate(argv or []):
        if arg in ("--revision", "--hf-revision", "--model-revision") and i + 1 < len(argv):
            return argv[i + 1]
        if arg.startswith("--revision="):
            return arg.split("=", 1)[1]
    return environ.get("HF_REVISION")


def _weight_files(path):
    """Resolve one weights argument to the file or shard set it names."""
    if os.path.isfile(path):
        m = re.match(r"^(.*)-(\d{5})-of-(\d{5})\.gguf$", path)
        if m:
            stem, count = m.group(1), int(m.group(3))
            shards = [f"{stem}-{i:05d}-of-{count:05d}.gguf" for i in range(1, count + 1)]
            if 1 < count <= 512 and all(os.path.isfile(p) for p in shards):
                return shards, None
        return [path], None
    if not os.path.isdir(path):
        return [], "weights path is neither a readable file nor a directory"
    index = os.path.join(path, "model.safetensors.index.json")
    if os.path.isfile(index):
        try:
            with open(index, encoding="utf-8") as f:
                weight_map = json.load(f).get("weight_map") or {}
            files = sorted({os.path.join(path, name) for name in weight_map.values()})
            files = [p for p in files if os.path.isfile(p)]
            if files:
                return files, None
        except (OSError, json.JSONDecodeError):
            pass
    try:
        names = os.listdir(path)
    except OSError as e:
        return [], f"weights directory is not readable: {e}"
    files = sorted(
        os.path.join(path, name) for name in names if name.endswith((".safetensors", ".gguf"))
    )
    return files, None if files else "no safetensors or GGUF weights were visible in the directory"


def _hash_weight_files(files):
    entries = []
    reasons = {}
    for path in files:
        digest, reason = _sha256_file(path)
        entry = {
            "path": path,
            "sha256": digest,
            "size_bytes": os.path.getsize(path) if os.path.exists(path) else None,
        }
        if reason:
            entry["_unavailable"] = {"sha256": reason}
            reasons[path] = reason
        entries.append(entry)
    manifest = None
    if entries and all(e.get("sha256") for e in entries):
        blob = json.dumps(
            [
                {
                    "name": os.path.basename(e["path"]),
                    "size_bytes": e["size_bytes"],
                    "sha256": e["sha256"],
                }
                for e in entries
            ],
            sort_keys=True,
            separators=(",", ":"),
        )
        manifest = hashlib.sha256(blob.encode("ascii")).hexdigest()
    return entries, manifest, reasons


def _weights_metadata(argv, environ=None):
    revision = _revision_from_args(argv, environ)
    resolve_reason = None
    for path in _weight_candidates(argv):
        files, resolve_reason = _weight_files(path)
        if not files:
            continue
        entries, manifest, reasons = _hash_weight_files(files)
        unavailable = {}
        if len(entries) > 1:
            unavailable["sha256"] = (
                "the weights are sharded; use manifest_sha256 and the per-file hashes"
            )
        if not revision:
            unavailable["hf_revision"] = "a local file or directory has no Hugging Face revision"
        if reasons:
            unavailable["files"] = "; ".join(
                f"{os.path.basename(p)}: {r}" for p, r in reasons.items()
            )
        return {
            "path": path,
            "sha256": entries[0].get("sha256") if len(entries) == 1 else None,
            "manifest_sha256": manifest,
            "files": entries,
            "size_bytes": sum(e.get("size_bytes") or 0 for e in entries),
            "hf_revision": revision,
            "_unavailable": unavailable,
        }
    return {
        "path": None,
        "sha256": None,
        "manifest_sha256": None,
        "files": [],
        "hf_revision": revision,
        "_unavailable": {
            "path": resolve_reason
            or "no local weights file or directory was visible in the serving command line",
            "sha256": "weights are remote, hidden by the service, or not visible to this user",
            "manifest_sha256": "no readable local weight files were available to hash",
            **(
                {
                    "hf_revision": "no --revision flag or HF_REVISION environment variable was recorded"
                }
                if not revision
                else {}
            ),
        },
    }


def _collect_engine(cfg):
    base_url = getattr(cfg, "base_url", None) if cfg is not None else None
    model = getattr(cfg, "model", None) if cfg is not None else None
    proc, proc_reason = _select_engine_process(base_url, model)
    endpoint_meta, endpoint_reason = _endpoint_version(base_url)
    argv = proc["argv"] if proc else []
    version = None
    version_reason = None
    probed_commit = None
    if endpoint_meta and endpoint_meta.get("version"):
        version = str(endpoint_meta["version"])
    else:
        version, version_reason, probed_commit = _version_probe(proc)
    name = proc["name"] if proc else None
    if name in (None, "vllm"):
        launcher, launcher_reason = _launcher_metadata()
    else:
        launcher, launcher_reason = (
            None,
            f"the m-bench vLLM launcher does not describe the selected {name} process",
        )
    launcher_active = None
    launcher_state_reason = None
    launcher_image_digest = None
    if launcher:
        launcher_active, launcher_state_reason = _systemd_active(launcher.get("systemd_unit"))
        launcher["active"] = launcher_active
        if launcher_active is None:
            launcher.setdefault("_unavailable", {})["active"] = launcher_state_reason
        if launcher_active:
            launcher_image_digest = launcher.get("image_digest")
    quant = _infer_quantization(
        model or "",
        getattr(cfg, "serving_config", "") or "",
        " ".join(argv),
        str((endpoint_meta or {}).get("model_ftype") or ""),
    )
    binary_sha256, binary_reason = _engine_binary_sha256(proc)
    proc_env = _process_env(proc["pid"]) if proc else None
    environment = _selective_env(proc_env) if proc_env is not None else None
    environment_source = "serving process" if proc_env is not None else "inaccessible"
    launch_unavailable = {}
    if proc_env is None:
        launch_unavailable["environment"] = (
            "the serving process environment is not readable; benchmark-process "
            "environment is not a substitute"
        )
    if not argv:
        launch_unavailable["argv"] = proc_reason or "no serving-engine command line was identified"
        launch_unavailable["flags"] = proc_reason or "no serving-engine command line was identified"
    engine = {
        "name": name,
        "version": version,
        "image_digest_or_commit": (
            (endpoint_meta or {}).get("commit") or probed_commit or launcher_image_digest
        ),
        "binary_sha256": binary_sha256,
        "endpoint": base_url,
        "endpoint_metadata": endpoint_meta,
        "model_id": model,
        "served_model_id": getattr(cfg, "served_model_id", None) if cfg is not None else None,
        "serving_config": (getattr(cfg, "serving_config", None) or None)
        if cfg is not None
        else None,
        "quantization": quant,
        "launch": {
            "pid": proc["pid"] if proc else None,
            "argv": _redact_cmdline(argv) if argv else None,
            "flags": _redact_cmdline(argv[1:]) if argv else None,
            "environment": environment,
            "environment_source": environment_source,
            "launcher": launcher,
            **({"_unavailable": launch_unavailable} if launch_unavailable else {}),
        },
        "weights": _weights_metadata(argv, proc_env or {}),
    }
    if launcher is None and launcher_reason:
        engine["launch"].setdefault("_unavailable", {})["launcher"] = launcher_reason
    unavailable = {}
    if proc_reason:
        unavailable["name"] = proc_reason
        unavailable["launch"] = proc_reason
    if version is None:
        unavailable["version"] = (
            version_reason or endpoint_reason or "engine version is unavailable"
        )
    if not engine["image_digest_or_commit"]:
        unavailable["image_digest_or_commit"] = (
            "no container image digest or engine commit is exposed"
        )
    if not engine["binary_sha256"]:
        unavailable["binary_sha256"] = (
            binary_reason or "the serving-engine binary could not be hashed"
        )
    if endpoint_meta is None:
        unavailable["endpoint_metadata"] = endpoint_reason
    if launcher is None:
        unavailable["launcher"] = launcher_reason
    if quant is None:
        unavailable["quantization"] = (
            "not inferable from the model id, serving config or launch flags"
        )
    if engine["served_model_id"] is None:
        unavailable["served_model_id"] = (
            "no separate served-model id was configured; the endpoint model id is the only recorded id"
        )
    if engine["serving_config"] is None:
        unavailable["serving_config"] = (
            "the benchmark was not attributed to a named m-bench serving config"
        )
    if engine["model_id"] is None:
        unavailable["model_id"] = "the benchmark configuration did not record an endpoint model id"
    if engine["endpoint"] is None:
        unavailable["endpoint"] = (
            "the benchmark configuration did not record an OpenAI-compatible endpoint"
        )
    if unavailable:
        engine["_unavailable"] = unavailable
    return engine


def _gpu_dynamic():
    try:
        rows = _query_gpu(_DYNAMIC_GPU_FIELDS)
    except Exception as e:  # noqa: BLE001
        return {
            "gpus": None,
            "gpu_processes": None,
            "_unavailable": {"gpus": str(e), "gpu_processes": str(e)},
        }
    throttle_error = None
    try:
        throttles = _query_gpu((_THROTTLE_GPU_FIELD,))
        for row, throttle in zip(rows, throttles):
            row[_THROTTLE_GPU_FIELD] = throttle.get(_THROTTLE_GPU_FIELD)
    except Exception as e:  # noqa: BLE001 — older drivers lack the throttle query field
        throttle_error = str(e)
        for row in rows:
            row[_THROTTLE_GPU_FIELD] = None
    proc_error = None
    try:
        procs = parse_nvidia_query_csv(
            _run(
                [
                    "nvidia-smi",
                    "--query-compute-apps=pid,process_name,used_memory",
                    "--format=csv,noheader",
                ],
                timeout=2,
            ),
            ("pid", "process_name", "used_memory"),
        )
    except Exception as e:  # noqa: BLE001
        procs = None
        proc_error = str(e)
    out = {"gpus": [], "gpu_processes": procs}
    if proc_error:
        out.setdefault("_unavailable", {})["gpu_processes"] = proc_error
    if throttle_error:
        out.setdefault("_unavailable", {})["gpu_throttle_state"] = throttle_error
    for i, row in enumerate(rows):
        clocks = {"sm": row.get("clocks.sm"), "memory": row.get("clocks.mem")}
        gpu_unavailable = {}
        if clocks["sm"] is None:
            clocks.setdefault("_unavailable", {})["sm"] = (
                "current SM clock is not exposed by this GPU or driver"
            )
        if clocks["memory"] is None:
            clocks.setdefault("_unavailable", {})["memory"] = (
                "current memory clock is not exposed by this GPU or driver"
            )
        for field, key in (
            ("utilization.gpu", "utilization_percent"),
            ("utilization.memory", "memory_utilization_percent"),
            ("temperature.gpu", "temperature_c"),
            ("power.draw", "power_draw_w"),
        ):
            if row.get(field) is None:
                gpu_unavailable[key] = "not exposed by nvidia-smi on this GPU or driver"
        if row.get(_THROTTLE_GPU_FIELD) is None:
            gpu_unavailable["throttle_reasons"] = (
                throttle_error or "throttle state is not exposed by this GPU or driver"
            )
        gpu = {
            "index": i,
            "utilization_percent": row.get("utilization.gpu"),
            "memory_utilization_percent": row.get("utilization.memory"),
            "temperature_c": row.get("temperature.gpu"),
            "clocks_mhz": clocks,
            "power_draw_w": row.get("power.draw"),
            "throttle_reasons": row.get("clocks_event_reasons.active"),
        }
        if gpu_unavailable:
            gpu["_unavailable"] = gpu_unavailable
        out["gpus"].append(gpu)
    return out


def collect_background():
    """One point-in-time load/GPU/temperature observation."""
    try:
        load = list(os.getloadavg())
    except (OSError, AttributeError):
        load = None
    mem = _meminfo()
    out = {
        "captured_at": utcnow(),
        "load_average": load,
        "memory": {
            "ram_bytes": mem.get("ram_bytes"),
            "swap_bytes": mem.get("swap_bytes"),
        },
    }
    out.update(_gpu_dynamic())
    if load is None:
        _missing(out, "load_average", "os.getloadavg is unsupported on this platform")
    return out


def capture_snapshot(cfg=None):
    """Capture one complete start/end snapshot; individual probes may be null."""
    try:
        return {
            "captured_at": utcnow(),
            "host": _collect_host(),
            "os": _collect_os(),
            "serving_engine": _collect_engine(cfg),
            "background": collect_background(),
        }
    except Exception as e:  # noqa: BLE001 — absolute last-resort guard
        return {
            "captured_at": utcnow(),
            "host": {"_unavailable": {"host": str(e)}},
            "os": {"python": {"version": platform.python_version()}},
            "serving_engine": {"_unavailable": {"serving_engine": str(e)}},
            "background": {"_unavailable": {"background": str(e)}},
        }


def _git_commit():
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    try:
        return _run(["git", "-C", root, "rev-parse", "HEAD"], timeout=2).strip()
    except Exception:  # noqa: BLE001
        return None


def _git_dirty():
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    try:
        return bool(_run(["git", "-C", root, "status", "--porcelain=v1"], timeout=2).strip())
    except Exception:  # noqa: BLE001
        return None


def _package_version():
    try:
        return metadata.version("m-bench")
    except metadata.PackageNotFoundError:
        pyproject = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "pyproject.toml"
        )
        m = re.search(r'^version\s*=\s*"([^"]+)"', _read(pyproject) or "", re.MULTILINE)
        return m.group(1) if m else None


def harness_metadata(cfg=None, suite_hash_value=None, harness_block=None):
    """The benchmark-side provenance the issue calls Harness."""
    block = dict(harness_block or {})
    name = (
        getattr(cfg, "harness", None)
        or block.get("harness")
        or block.get("name")
        or "built-in loop"
    )
    out = {
        "name": name,
        "m_bench_version": _package_version(),
        "m_bench_commit": _git_commit(),
        "m_bench_dirty": _git_dirty(),
        "suite_hash": suite_hash_value,
        "details": block,
    }
    if not out["m_bench_commit"]:
        _missing(out, "m_bench_commit", "not running from a readable git checkout")
    if not out["m_bench_version"]:
        _missing(out, "m_bench_version", "the m-bench distribution version is unavailable")
    if out["m_bench_dirty"] is None:
        _missing(out, "m_bench_dirty", "git working-tree state is not readable")
    return out


_HASH_DROP_KEYS = {
    "captured_at",
    "background",
    "background_samples",
    "pid",
    "endpoint_metadata",
}


def _canonical(value):
    """Canonical JSON value for hashing: stable fields only, deterministic order."""
    if isinstance(value, dict):
        return {k: _canonical(v) for k, v in sorted(value.items()) if k not in _HASH_DROP_KEYS}
    if isinstance(value, list):
        return [_canonical(v) for v in value]
    return value


def stable_sut_view(sut):
    """The hardware/OS/serving-engine evidence ``sut_hash`` covers.

    Timestamps, process ids and measured background load are deliberately
    outside the hash.  The start and end snapshots both participate, so a
    hardware or engine change during the run is itself visible as a hash
    difference rather than silently averaged away.
    """
    return {
        side: {
            key: _canonical((sut.get(side) or {}).get(key) or {})
            for key in ("host", "os", "serving_engine")
        }
        for side in ("start", "end")
    }


def sut_hash(sut):
    """Deterministic sha256 over the stable SUT identity."""
    blob = json.dumps(
        stable_sut_view(sut),
        sort_keys=True,
        ensure_ascii=True,
        separators=(",", ":"),
        default=str,
    )
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


class SutCollection:
    """In-progress SUT capture for one benchmark run.

    Construction captures the start snapshot and starts a lightweight daemon
    sampler.  ``finish`` captures the end snapshot, stops the sampler, attaches
    harness provenance and returns the JSON-serialisable block plus its hash.
    """

    def __init__(self, cfg=None, harness_block=None, interval=15.0):
        self.cfg = cfg
        self.harness_block = harness_block
        self.interval = interval
        self.start = capture_snapshot(cfg)
        self.samples = []
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._sample_loop, name="benchkit-sut", daemon=True)
        self._thread.start()

    def _sample_loop(self):
        while not self._stop.wait(self.interval):
            try:
                self.samples.append(collect_background())
            except Exception as e:  # noqa: BLE001
                self.samples.append(
                    {"captured_at": utcnow(), "_unavailable": {"background": str(e)}}
                )

    def finish(self, suite_hash_value=None):
        self._stop.set()
        self._thread.join(timeout=3)
        end = capture_snapshot(self.cfg)
        sut = {
            "schema_version": SUT_SCHEMA_VERSION,
            "start": self.start,
            "end": end,
            "background_samples": self.samples,
            "harness": harness_metadata(self.cfg, suite_hash_value, self.harness_block),
        }
        return sut, sut_hash(sut)


def begin_collection(cfg=None, harness_block=None, interval=15.0):
    """Begin a run's SUT collection. Never raises for probe failures."""
    try:
        return SutCollection(cfg, harness_block=harness_block, interval=interval)
    except Exception as e:  # noqa: BLE001 — even thread creation must not stop benchmarking
        snapshot = capture_snapshot(cfg)
        return ImmediateCollection(
            cfg,
            harness_block=harness_block,
            start=snapshot,
            error=f"SUT monitor could not start: {e}",
        )


class ImmediateCollection:
    """Collection used when no long-running benchmark lifecycle exists."""

    def __init__(self, cfg=None, harness_block=None, start=None, error=None):
        self.cfg = cfg
        self.harness_block = harness_block
        self.start = start or capture_snapshot(cfg)
        self.error = error

    def finish(self, suite_hash_value=None):
        end = capture_snapshot(self.cfg)
        sut = {
            "schema_version": SUT_SCHEMA_VERSION,
            "start": self.start,
            "end": end,
            "background_samples": [],
            "harness": harness_metadata(self.cfg, suite_hash_value, self.harness_block),
        }
        if self.error:
            sut["_unavailable"] = {"background_samples": self.error}
        return sut, sut_hash(sut)


def immediate_collection(cfg=None, harness_block=None):
    """A two-snapshot collection for direct calls to ``fingerprint.stamp``."""
    return ImmediateCollection(cfg, harness_block=harness_block)
