"""Apply a precomputed Landlock ruleset, then exec the requested command.

This file is executed as a fresh Python process by ``sandbox.wrap``. It is kept
separate because Landlock restriction is irreversible: benchkit itself must
never install the ruleset in the benchmark process. Everything needed for the
exec (notably ctypes) is imported before the ruleset is applied.
"""

import base64
import ctypes
import json
import os
import sys
import zlib

# asm-generic syscall numbers (x86_64, aarch64, riscv and the other modern
# architectures Linux builds for). Landlock has never been assigned a different
# number on an architecture Python commonly runs on.
SYS_LANDLOCK_CREATE_RULESET = 444
SYS_LANDLOCK_ADD_RULE = 445
SYS_LANDLOCK_RESTRICT_SELF = 446

PR_SET_NO_NEW_PRIVS = 38
LANDLOCK_RULE_PATH_BENEATH = 1

FS_EXECUTE = 1 << 0
FS_WRITE_FILE = 1 << 1
FS_READ_FILE = 1 << 2
FS_READ_DIR = 1 << 3
FS_REFER = 1 << 13
FS_TRUNCATE = 1 << 14
FS_IOCTL_DEV = 1 << 15


class _RulesetAttr(ctypes.Structure):
    # ABI 1's prefix. Passing this shorter, stable size is the documented
    # compatibility mechanism; the network/scope fields added later stay zero.
    _fields_ = [("handled_access_fs", ctypes.c_uint64)]


class _PathBeneathAttr(ctypes.Structure):
    # packed is the kernel ABI's MSVC-compatible layout; say so explicitly.
    # Python 3.14 warns when _pack_ is allowed to imply it, and Python 3.19
    # is slated to make the implicit layout an error.
    _layout_ = "ms"
    _pack_ = 1
    _fields_ = [("allowed_access", ctypes.c_uint64), ("parent_fd", ctypes.c_int32)]


def _libc():
    return ctypes.CDLL(None, use_errno=True)


def _raise_errno(prefix):
    err = ctypes.get_errno()
    raise OSError(err, f"{prefix}: {os.strerror(err)}")


def abi_version():
    """Highest Landlock ABI the kernel supports, or 0 when unavailable."""
    libc = _libc()
    return int(libc.syscall(SYS_LANDLOCK_CREATE_RULESET, 0, 0, 1))


def supported_fs_rights(abi):
    """Filesystem rights defined at *abi* (network and scope stay unhandled)."""
    rights = (1 << 13) - 1  # ABI 1: bits 0..12
    if abi >= 2:
        rights |= FS_REFER
    if abi >= 3:
        rights |= FS_TRUNCATE
    if abi >= 5:
        rights |= FS_IOCTL_DEV
    return rights


def _decode_spec_file(path):
    """Read, unlink and decode the parent-written policy file.

    The policy lists every sibling path used to punch holes out of broad
    grants. Passing it in argv would disclose directory names the sandbox
    deliberately does not list, and very large policies could hit ARG_MAX. The
    file lives in the protected scoring root and is removed before the ruleset
    is installed, so the agent never inherits a readable copy.
    """
    try:
        with open(path, "rb") as f:
            encoded = f.read()
    finally:
        try:
            os.unlink(path)
        except OSError:
            pass
    raw = base64.urlsafe_b64decode(encoded)
    return json.loads(zlib.decompress(raw).decode("utf-8"))


def apply_rules(rules):
    """Install *rules* as this process's irreversible Landlock domain."""
    libc = _libc()
    abi = abi_version()
    if abi < 1:
        raise OSError("Landlock is not supported by this kernel")
    handled = supported_fs_rights(abi)

    if libc.prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0) != 0:
        _raise_errno("prctl(PR_SET_NO_NEW_PRIVS) failed")

    attr = _RulesetAttr(handled)
    ruleset_fd = libc.syscall(
        SYS_LANDLOCK_CREATE_RULESET, ctypes.byref(attr), ctypes.sizeof(attr), 0
    )
    if ruleset_fd < 0:
        _raise_errno("landlock_create_ruleset failed")
    try:
        for path, access in rules:
            access = int(access) & handled
            if not access:
                continue
            try:
                parent_fd = os.open(path, os.O_PATH | os.O_CLOEXEC)
            except OSError:
                # The parent-side policy compiler raced a deletion. A missing
                # path grants nothing and need not make the agent unstartable.
                continue
            try:
                rule = _PathBeneathAttr(access, parent_fd)
                rc = libc.syscall(
                    SYS_LANDLOCK_ADD_RULE,
                    ruleset_fd,
                    LANDLOCK_RULE_PATH_BENEATH,
                    ctypes.byref(rule),
                    0,
                )
                if rc != 0:
                    _raise_errno(f"landlock_add_rule failed for {path}")
            finally:
                os.close(parent_fd)
        if libc.syscall(SYS_LANDLOCK_RESTRICT_SELF, ruleset_fd, 0) != 0:
            _raise_errno("landlock_restrict_self failed")
    finally:
        os.close(ruleset_fd)


def main():
    if len(sys.argv) < 3:
        print("landlock_exec: usage: SPEC COMMAND...", file=sys.stderr)
        return 126
    try:
        spec = _decode_spec_file(sys.argv[1])
        apply_rules(spec["rules"])
        argv = sys.argv[2:]
        os.execvpe(argv[0], argv, os.environ)
    except BaseException as exc:  # exec failure must not look like task output
        print(f"landlock_exec: {exc!r}", file=sys.stderr)
        return 126
    return 126


if __name__ == "__main__":
    raise SystemExit(main())
