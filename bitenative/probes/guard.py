"""A separate session restores only the imwheel process on this display."""
from contextlib import contextmanager
import os
from pathlib import Path
import select
import signal
import subprocess
import sys
import time

LIVE_ARGS = ["/usr/bin/imwheel"]
TEST_ARGS = [*LIVE_ARGS, "-d", "-p"]  # Foreground, no shared pid file.


def instances():
    display = os.fsencode("DISPLAY=" + os.environ["DISPLAY"])
    result = {}
    pids = subprocess.run(["pgrep", "-x", "-u", str(os.getuid()), "imwheel"],
                          capture_output=True, text=True, timeout=2)
    if pids.returncode not in (0, 1):
        raise RuntimeError("cannot check imwheel")
    for pid in pids.stdout.split():
        path = Path("/proc") / pid
        try:
            if os.readlink(path / "exe") != LIVE_ARGS[0]:
                continue
            if display not in (path / "environ").read_bytes().split(b"\0"):
                continue
            argv = (path / "cmdline").read_bytes().rstrip(b"\0").split(b"\0")
            result[int(pid)] = [*LIVE_ARGS, *map(os.fsdecode, argv[1:])]
        except (ProcessLookupError, FileNotFoundError):
            continue
    return result


def stop(pid, expected):
    fd = os.pidfd_open(pid)
    try:
        if instances() != {pid: expected}:
            raise RuntimeError("imwheel configuration changed")
        signal.pidfd_send_signal(fd, signal.SIGTERM)
        if not select.select([fd], [], [], 3)[0]:
            raise RuntimeError("imwheel did not stop")
    finally:
        os.close(fd)


def restore(args):
    if not instances():
        child = subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                 stderr=subprocess.DEVNULL, start_new_session=True)
        if args == LIVE_ARGS:
            child.wait(3)  # default imwheel forks
    time.sleep(0.25)
    if list(instances().values()) != [args]:
        raise RuntimeError("check imwheel on this display")


def watch(pid, args, seconds):
    # Ignore terminal/session shutdown. Parent death closes stdin immediately.
    # Caught handlers reset on exec. SIG_IGN would leak into imwheel.
    for sig in (signal.SIGHUP, signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: None)
    try:
        stop(pid, args)
        print("paused", flush=True)
        select.select([sys.stdin], [], [], seconds)
    finally:
        restore(args)


@contextmanager
def suspend(args, seconds):
    before = instances()
    if list(before.values()) != [args] or args not in (TEST_ARGS, LIVE_ARGS):
        raise RuntimeError("expected one matching imwheel on this display")
    pid = next(iter(before))
    command = [sys.executable, __file__, str(pid), str(seconds), "test" if args == TEST_ARGS else "live"]
    with subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          start_new_session=True, text=True) as supervisor:
        try:
            if not select.select([supervisor.stdout], [], [], 6)[0] or supervisor.stdout.readline() != "paused\n":
                raise RuntimeError("supervisor could not pause imwheel")
            yield supervisor.pid
        finally:
            supervisor.stdin.close()
            status = supervisor.wait(timeout=9)
            if status or list(instances().values()) != [args]:
                restore(args)


if __name__ == "__main__":
    _, pid, seconds, mode = sys.argv
    watch(int(pid), TEST_ARGS if mode == "test" else LIVE_ARGS, None if seconds == "lifetime" else int(seconds))
