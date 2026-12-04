"""Keep what scores a run out of reach of the agent being scored (issues #84, #96).

A harness agent gets a real shell on this machine, and the built-in loop's
`run_python` executes whatever the model writes. Both run as the same user as
benchkit, so file permissions protect nothing: an agent could simply read the
hidden tests out of `benchkit/agentic/tasks_hard.py`, out of `results/` (whose
traces quote them), out of the git history, or out of a coding harness's session
transcripts after an earlier leak.

This module wraps every agent-side subprocess in an OS sandbox that denies read
and write access to:

- the installed ``benchkit`` package (the hidden tests live in its source);
- the repository checkout it was loaded from, if any (``.git`` history,
  ``results/``, docs), and when that checkout is a git worktree, the main
  checkout and every sibling worktree too (each holds its own copy of the
  hidden tests);
- the scoring directory where `Workspace.check` materialises hidden tests.

Python virtualenvs inside the checkout stay readable, so an agent whose
``python3`` resolves to the repo's ``.venv`` can still run code. Claude Code's
``projects`` transcript directory stays writable but is not readable: Claude can
still record a session, while the agent cannot use old transcripts as a side
channel for hidden-test text. Other supported harnesses mingle session content
with operational state in stores that cannot be write-only without breaking the
harness; when those stores exist, `describe()` declines to claim protection.

Mechanisms: ``sandbox-exec`` on macOS and Landlock on Linux. Where neither is
available the command runs unwrapped and `describe()` reports ``"none"`` so the
result file says the hidden tests were *not* protected, rather than implying
they were. ``BENCH_SANDBOX=0`` turns wrapping off explicitly (recorded as
``"disabled"``).
"""

import base64
import glob
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import zlib

from .landlock_exec import abi_version as _landlock_abi_version

_PKG_DIR = os.path.realpath(os.path.dirname(os.path.abspath(__file__)))

# Landlock filesystem rights. These values are stable UAPI constants. The
# sandbox is deliberately permissive apart from the protected holes: its job is
# to protect benchmark integrity, not to confine the agent generally.
FS_EXECUTE = 1 << 0
FS_WRITE_FILE = 1 << 1
FS_READ_FILE = 1 << 2
FS_READ_DIR = 1 << 3
FS_REMOVE_DIR = 1 << 4
FS_REMOVE_FILE = 1 << 5
FS_MAKE_CHAR = 1 << 6
FS_MAKE_DIR = 1 << 7
FS_MAKE_REG = 1 << 8
FS_MAKE_SOCK = 1 << 9
FS_MAKE_FIFO = 1 << 10
FS_MAKE_BLOCK = 1 << 11
FS_MAKE_SYM = 1 << 12
FS_REFER = 1 << 13
FS_TRUNCATE = 1 << 14
FS_IOCTL_DEV = 1 << 15

FS_RO = FS_EXECUTE | FS_READ_FILE | FS_READ_DIR
FS_RW = (
    FS_RO
    | FS_WRITE_FILE
    | FS_REMOVE_DIR
    | FS_REMOVE_FILE
    | FS_MAKE_CHAR
    | FS_MAKE_DIR
    | FS_MAKE_REG
    | FS_MAKE_SOCK
    | FS_MAKE_FIFO
    | FS_MAKE_BLOCK
    | FS_MAKE_SYM
    | FS_REFER
    | FS_TRUNCATE
    | FS_IOCTL_DEV
)
# Writes, regular-file/directory creation and truncation, but no read,
# directory listing, execute, unlink or cross-directory link/rename. This is
# for session transcripts a harness legitimately appends to. REFER is
# deliberately absent: a hard link or rename must not move a transcript outside
# the write-only hierarchy where a broader rule might make it readable.
FS_WRITE_ONLY = FS_WRITE_FILE | FS_MAKE_DIR | FS_MAKE_REG | FS_TRUNCATE
# Directory-only rights make the kernel reject a rule whose fd is a file.
FS_FILE_RIGHTS = FS_EXECUTE | FS_WRITE_FILE | FS_READ_FILE | FS_TRUNCATE | FS_IOCTL_DEV


def _repo_root():
    """The checkout benchkit was loaded from, or None for a plain install."""
    parent = os.path.dirname(_PKG_DIR)
    if os.path.isfile(os.path.join(parent, "pyproject.toml")):
        return parent
    return None


def _git(root, *args):
    """stdout of ``git -C root *args``, or None on any failure (never fatal)."""
    try:
        out = subprocess.run(["git", "-C", root, *args], capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return None
    return out.stdout if out.returncode == 0 else None


def _is_git_toplevel(root):
    """True only when *root* is itself the top of a git working tree.

    A tarball or vendored copy nested inside an unrelated repository (a $HOME
    dotfiles repo, a monorepo) must not make that enclosing repository - and
    with it ~/.config, ~/.local/bin, ... - unreadable to the agent.
    """
    top = (_git(root, "rev-parse", "--show-toplevel") or "").strip()
    return bool(top) and os.path.realpath(top) == os.path.realpath(root)


def _git_common_dir(root):
    """The shared .git of a worktree checkout: it holds the whole history."""
    d = (_git(root, "rev-parse", "--git-common-dir") or "").strip()
    return os.path.realpath(os.path.join(root, d)) if d else None


def _git_worktrees(root):
    """Every working tree of the repository *root* belongs to (main included)."""
    out = _git(root, "worktree", "list", "--porcelain") or ""
    return [
        os.path.realpath(line[len("worktree ") :])
        for line in out.splitlines()
        if line.startswith("worktree ") and line[len("worktree ") :].strip()
    ]


def scoring_root():
    """The directory `Workspace.check` scores in: protected, never an agent's cwd.

    In a git checkout this lives beneath the repository's common ``.git``
    directory. That directory is already one of the protected holes, which
    matters on Landlock: a protected child makes its parent ineligible for a
    broad grant, so keeping scoring under ``/tmp`` would prevent agents from
    creating new temporary files there. An unknown subdirectory is inert to git
    and is not part of the working tree, so scoring cannot dirty the checkout.

    Outside a git checkout there is no such already-protected parent; fall back
    to a dedicated subdirectory of the temp dir. Either way the directory is a
    dedicated per-user root, never a parent of an agent workspace.
    """
    uid = getattr(os, "getuid", lambda: "user")()
    candidates = []
    root = _repo_root()
    if root and _is_git_toplevel(root):
        common = _git_common_dir(root)
        if common and os.path.isdir(common):
            candidates.append(os.path.join(common, f"benchkit-scoring-{uid}"))
    candidates.append(os.path.join(tempfile.gettempdir(), f"benchkit-scoring-{uid}"))
    last_error = None
    for base in candidates:
        try:
            os.makedirs(base, mode=0o700, exist_ok=True)
            return os.path.realpath(base)
        except OSError as exc:
            last_error = exc
    raise last_error or OSError("no writable scoring root")


def protected_paths():
    """Directories an agent may neither read nor write."""
    paths = [_PKG_DIR, scoring_root()]
    root = _repo_root()
    if root:
        paths.append(root)
    if root and _is_git_toplevel(root):
        common = _git_common_dir(root)
        if common:
            paths.append(common)
            # From a worktree the common dir is <main checkout>/.git: the main
            # checkout's working tree holds the hidden tests and results/ too.
            if os.path.basename(common) == ".git" and common != os.path.realpath(
                os.path.join(root, ".git")
            ):
                paths.append(os.path.dirname(common))
        paths += _git_worktrees(root)
    # Drop any path already covered by another one.
    paths = sorted(set(paths))
    return [p for p in paths if not any(p != q and p.startswith(q + os.sep) for q in paths)]


def transcript_paths():
    """Existing harness transcript roots that may already quote hidden tests.

    Claude Code stores session transcripts below ``~/.claude/projects`` (or
    below ``$CLAUDE_CONFIG_DIR/projects`` when that variable is in use). Only
    existing roots are punched out of the read policy; when no root exists
    there is no known readable copy to protect, and Claude remains able to
    create its normal directory layout.
    """
    homes = {os.path.realpath(os.path.expanduser("~/.claude"))}
    configured = os.environ.get("CLAUDE_CONFIG_DIR", "").strip()
    if configured:
        homes.add(os.path.realpath(os.path.expanduser(configured)))
    out = []
    for base in homes:
        projects = os.path.join(base, "projects")
        if os.path.isdir(projects):
            out.append(os.path.realpath(projects))
    return sorted(set(out))


def unprotected_transcript_paths():
    """Existing harness session stores that this sandbox cannot make write-only.

    Claude keeps transcripts in their own ``projects`` tree, which
    ``transcript_paths()`` can punch out as write-only. The other supported
    harnesses are not separable that way: opencode and Devin keep session
    content in the same databases/state trees their CLI reads while running,
    and pi's session tree is read by the harness when a session is continued.
    Making those stores write-only would break the harness being measured, so
    their existence means the sandbox must not claim hidden-test protection.
    The check is deliberately conservative: these paths may be clean, but if
    they exist benchkit cannot prove that an earlier unsandboxed run did not
    record hidden-test text there.
    """
    home = os.path.realpath(os.path.expanduser("~"))
    xdg_data = os.environ.get("XDG_DATA_HOME", "").strip()
    data_homes = {
        os.path.realpath(os.path.expanduser(xdg_data))
        if xdg_data
        else os.path.realpath(os.path.expanduser("~/.local/share"))
    }
    # These harnesses use platform data directories on macOS on some installs.
    # Checking an absent path is cheap; missing one that exists would overstate
    # protection.
    data_homes.add(os.path.join(home, "Library", "Application Support"))

    out = []
    for data_home in data_homes:
        opencode = os.path.join(data_home, "opencode")
        for name in (
            "opencode.db",
            "opencode.db-shm",
            "opencode.db-wal",
            "log",
            "repos",
            "shell",
            "snapshot",
            "tool-output",
        ):
            p = os.path.join(opencode, name)
            if os.path.exists(p):
                out.append(os.path.realpath(p))

        devin = os.path.join(data_home, "devin", "cli")
        for name in (
            "sessions.db",
            "sessions.db-shm",
            "sessions.db-wal",
            "logs",
            "summaries",
            "transcripts",
        ):
            p = os.path.join(devin, name)
            if os.path.exists(p):
                out.append(os.path.realpath(p))

    xdg_state = os.environ.get("XDG_STATE_HOME", "").strip()
    state_homes = {
        os.path.realpath(os.path.expanduser(xdg_state))
        if xdg_state
        else os.path.realpath(os.path.expanduser("~/.local/state"))
    }
    state_homes.add(os.path.join(home, "Library", "Application Support"))
    for state_home in state_homes:
        for name in ("prompt-history.jsonl", "session.json"):
            p = os.path.join(state_home, "opencode", name)
            if os.path.exists(p):
                out.append(os.path.realpath(p))

    agent_dirs = {os.path.realpath(os.path.expanduser("~/.pi/agent"))}
    configured = os.environ.get("PI_CODING_AGENT_DIR", "").strip()
    if configured:
        agent_dirs.add(os.path.realpath(os.path.expanduser(configured)))
    for agent_dir in agent_dirs:
        sessions = os.path.join(agent_dir, "sessions")
        if os.path.isdir(sessions):
            out.append(os.path.realpath(sessions))
    return sorted(set(out))


def readable_exceptions(protected=None):
    """Directories inside a protected path that must stay readable.

    Every virtualenv (a dir holding ``pyvenv.cfg``) at the top of the checkout,
    plus the running interpreter's prefixes when they live under a protected
    path — otherwise ``python3`` itself would fail to start in the sandbox.
    """
    protected = protected_paths() if protected is None else protected
    out = set()
    root = _repo_root()
    if root:
        try:
            for name in os.listdir(root):
                d = os.path.join(root, name)
                if os.path.isfile(os.path.join(d, "pyvenv.cfg")):
                    out.add(os.path.realpath(d))
        except OSError:
            pass
    for prefix in (sys.prefix, sys.base_prefix):
        p = os.path.realpath(prefix)
        if any(p == q or p.startswith(q + os.sep) for q in protected):
            out.add(p)
    return sorted(out)


def installed_copies(allowed):
    """A non-editable benchkit installed inside a re-allowed virtualenv."""
    out = []
    for venv in allowed:
        out += glob.glob(os.path.join(venv, "lib", "python*", "site-packages", "benchkit"))
        out += glob.glob(os.path.join(venv, "Lib", "site-packages", "benchkit"))
    return sorted(os.path.realpath(p) for p in out)


def mechanism():
    """``"sandbox-exec"``, ``"landlock"``, ``"none"`` or ``"disabled"``."""
    if os.environ.get("BENCH_SANDBOX", "").strip().lower() in ("0", "off", "false", "no"):
        return "disabled"
    if sys.platform == "darwin" and shutil.which("sandbox-exec"):
        return "sandbox-exec"
    if sys.platform.startswith("linux") and _landlock_abi_version() >= 1:
        return "landlock"
    return "none"


def _profile(n_denied, n_allowed, n_redenied=0, n_writeonly=0):
    """SBPL profile; paths arrive as -D parameters so nothing needs escaping."""
    lines = ["(version 1)", "(allow default)"]
    lines += [f'(deny file-read* file-write* (subpath (param "DENY{i}")))' for i in range(n_denied)]
    # Later rules win: re-allow reading (only) the virtualenvs...
    lines += [f'(allow file-read* (subpath (param "ALLOW{i}")))' for i in range(n_allowed)]
    # ...except any copy of benchkit installed inside one of them.
    lines += [
        f'(deny file-read* file-write* (subpath (param "REDENY{i}")))' for i in range(n_redenied)
    ]
    # Transcripts can be created/appended but never read back inside the
    # agent. Do not use file-write* here: unlink, link and rename operations
    # must stay denied so a transcript cannot be moved or hard-linked out from
    # under the write-only rule.
    lines += [
        f'(allow file-write-create file-write-data (subpath (param "WRITEONLY{i}")))'
        for i in range(n_writeonly)
    ]
    return "\n".join(lines)


def _is_within(path, root):
    path = os.path.realpath(path)
    root = os.path.realpath(root)
    if root == os.sep:
        return path.startswith(os.sep)
    return path == root or path.startswith(root + os.sep)


def _mask_for_path(path, access):
    """Drop directory-only rights for a file rule (the kernel rejects them)."""
    if os.path.isdir(path):
        return access
    return access & FS_FILE_RIGHTS


def _expand_tree(root, access, blocked):
    """Grant *root* recursively except for every path in *blocked*.

    Landlock has no negative rules: once a directory is granted, a descendant
    cannot be taken back. A hole is therefore compiled by descending through
    each ancestor of a blocked path and granting only its siblings. Direct
    files at those levels are granted as file rules; directories are granted
    recursively. The walk follows only exception-bearing branches plus one
    level of their siblings, not the whole filesystem.
    """
    root = os.path.realpath(root)
    blocked = [os.path.realpath(p) for p in blocked]
    if any(_is_within(root, b) for b in blocked):
        return []
    if not any(_is_within(b, root) for b in blocked):
        return [(root, _mask_for_path(root, access))]
    out = []
    try:
        names = sorted(os.listdir(root))
    except OSError:
        return out
    for name in names:
        path = os.path.realpath(os.path.join(root, name))
        if any(_is_within(path, b) for b in blocked):
            continue
        if any(_is_within(b, path) for b in blocked):
            out += _expand_tree(path, access, blocked)
        else:
            out.append((path, _mask_for_path(path, access)))
    return out


def _merge_rules(rules):
    merged = {}
    for path, access in rules:
        path = os.path.realpath(path)
        merged[path] = merged.get(path, 0) | int(access)
    return sorted((p, a) for p, a in merged.items() if a)


def landlock_rules():
    """Compile the benchmark-integrity policy into Landlock path grants.

    The baseline is the whole filesystem read/write (still constrained by
    ordinary Unix permissions), minus the protected holes. This is the closest
    Landlock equivalent of macOS's ``(allow default)`` profile. Virtualenvs
    inside the protected checkout are then re-opened read-only, and transcript
    roots write-only.
    """
    protected = protected_paths()
    transcripts = transcript_paths()
    rules = _expand_tree("/", FS_RW, protected + transcripts)

    allowed = readable_exceptions(protected)
    redenied = installed_copies(allowed)
    for venv in allowed:
        rules += _expand_tree(venv, FS_RO, redenied)
    for transcript in transcripts:
        rules.append((transcript, _mask_for_path(transcript, FS_WRITE_ONLY)))
    return _merge_rules(rules)


def _landlock_spec():
    raw = json.dumps({"rules": landlock_rules()}, separators=(",", ":")).encode()
    return base64.urlsafe_b64encode(zlib.compress(raw, 9)).decode("ascii")


def _landlock_spec_path():
    """Write this launch's policy inside the protected scoring root.

    The launcher reads and unlinks it before installing the ruleset. Keeping it
    out of argv avoids leaking the compiled directory list and keeps large home
    directories away from ARG_MAX. Files whose launcher died before unlinking
    are harmless mode-0700 leftovers in the scoring root.
    """
    root = scoring_root()
    # A process killed between wrap() and exec leaves its policy behind. They
    # are valid for one launch only, so sweep old ones opportunistically.
    now = time.time()
    for old in glob.glob(os.path.join(root, ".landlock-policy-*")):
        try:
            if now - os.path.getmtime(old) > 3600:
                os.unlink(old)
        except OSError:
            pass
    fd, path = tempfile.mkstemp(prefix=".landlock-policy-", dir=root)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(_landlock_spec().encode("ascii"))
    except BaseException:
        try:
            os.unlink(path)
        except OSError:
            pass
        raise
    return path


def wrap(argv):
    """Return *argv* wrapped so it cannot read or write the protected paths."""
    m = mechanism()
    if m == "sandbox-exec":
        writeonly = transcript_paths()
        denied = sorted(set(protected_paths() + writeonly))
        allowed = readable_exceptions(protected_paths())
        out = [shutil.which("sandbox-exec") or "sandbox-exec"]
        for i, p in enumerate(denied):
            out += ["-D", f"DENY{i}={p}"]
        redenied = installed_copies(allowed)
        for i, p in enumerate(allowed):
            out += ["-D", f"ALLOW{i}={p}"]
        for i, p in enumerate(redenied):
            out += ["-D", f"REDENY{i}={p}"]
        for i, p in enumerate(writeonly):
            out += ["-D", f"WRITEONLY{i}={p}"]
        out += ["-p", _profile(len(denied), len(allowed), len(redenied), len(writeonly))]
        return out + list(argv)
    if m == "landlock":
        launcher = os.path.join(_PKG_DIR, "landlock_exec.py")
        return [sys.executable, "-I", launcher, _landlock_spec_path()] + list(argv)
    return list(argv)


def describe():
    """What a result file records about hidden-test protection.

    Local filesystem only: network access is left open (harnesses call hosted
    models), so a public copy of the repository stays fetchable. Other clones
    of this repository on the same disk are outside the local copy's protection
    boundary unless they are worktrees of this checkout.
    """
    m = mechanism()
    unprotected = unprotected_transcript_paths() if m in ("sandbox-exec", "landlock") else []
    out = {
        "mechanism": m,
        "hidden_tests_protected": m in ("sandbox-exec", "landlock") and not unprotected,
        "scope": "local filesystem",
    }
    if unprotected:
        # Names only, not paths: result files are often shared, and the home
        # directory itself is not benchmark data.
        out["unprotected_session_stores"] = sorted(
            {
                "opencode"
                if f"{os.sep}opencode{os.sep}" in p + os.sep or os.path.basename(p).startswith("opencode.db")
                else "devin"
                if f"{os.sep}devin{os.sep}" in p + os.sep
                else "pi"
                for p in unprotected
            }
        )
    return out


_warned = False


def warn_if_unprotected(stream=None):
    """Say once, loudly, when agents can read the hidden tests."""
    global _warned
    m = mechanism()
    unprotected = unprotected_transcript_paths() if m in ("sandbox-exec", "landlock") else []
    if (m in ("sandbox-exec", "landlock") and not unprotected) or _warned:
        return
    _warned = True
    if m == "disabled":
        why = "BENCH_SANDBOX=0"
    elif m in ("sandbox-exec", "landlock"):
        why = "existing harness session stores may contain hidden-test transcripts"
    else:
        why = "no sandbox mechanism is available on this platform"
    print(
        f"warning: hidden-test protection is incomplete ({why}); agent "
        "subprocesses can read the hidden tests of agentic-hard tasks, so those "
        "scores are not tamper-proof.",
        file=stream or sys.stderr,
    )
