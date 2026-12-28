"""Shared safety checks for isolated Day-0 clients."""
from contextlib import contextmanager
from pathlib import Path
import os
import socket
import struct
import subprocess
import time

from Xlib import display, error


def connect():
    d = display.Display()
    credentials = d.display.socket.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12)
    pid, uid, _ = struct.unpack("3i", credentials)
    if uid != os.getuid() or Path(f"/proc/{pid}/comm").read_text().strip() != "Xvfb":
        d.close()
        raise RuntimeError("run scripts/probe on a private Xvfb display")
    return d


def until(check, description, timeout=5):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        value = check()
        if value:
            return value
        time.sleep(0.025)
    raise TimeoutError(description)


@contextmanager
def application(command):
    with subprocess.Popen(command, stdout=subprocess.DEVNULL,
                          stderr=subprocess.DEVNULL) as proc:
        try:
            yield proc
        finally:
            proc.terminate()
            try:
                proc.wait(3)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()


def title(d, w):
    prop = w.get_full_property(d.intern_atom("_NET_WM_NAME"), 0)
    if prop:
        return prop.value if isinstance(prop.value, str) else bytes(prop.value).decode("utf-8")
    name = w.get_wm_name() or ""
    return name.decode() if isinstance(name, bytes) else name


def window(d, marker):
    def find():
        for w in d.screen().root.query_tree().children:
            try:
                if marker in title(d, w) and w.get_attributes().map_state == 2:
                    return w
            except error.BadWindow:
                continue
        return None
    return until(find, f"{marker} window missing", timeout=12)


def chrome_command(profile, mode=""):
    fragment = f"#{mode}" if mode else ""
    HERE = Path(__file__).resolve().parent
    return ["/usr/bin/google-chrome", "--ozone-platform=x11", "--no-first-run",
            "--no-default-browser-check", "--disable-background-networking",
            "--disable-sync", "--disable-extensions", "--disable-gpu",
            "--window-size=900,640", "--window-position=10,10",
            f"--user-data-dir={profile}", f"--app={(HERE / 'fixture.html').as_uri()}{fragment}"]
