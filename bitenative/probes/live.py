"""Supervised desktop measurement. No input injection or selection reads."""
import hashlib
from pathlib import Path
import re
import select
import subprocess
import tempfile
import time

from Xlib import X, display, error, protocol

from guard import LIVE_ARGS, instances, suspend
from support import application, chrome_command, connect, title, until


def find_browser(d, pid):
    root = d.screen().root
    clients = root.get_full_property(d.intern_atom("_NET_CLIENT_LIST"), 0)
    windows = (d.create_resource_object("window", wid) for wid in clients.value) if clients else (
        root.query_tree().children)
    for w in windows:
        try:
            owner = w.get_full_property(d.intern_atom("_NET_WM_PID"), 0)
            if owner and owner.value[0] == pid and title(d, w).startswith("BiteFixture "):
                return w
        except error.BadWindow:
            continue
    return None


def parse_motion(line):
    samples = [part.split(",") for part in line.split()]
    return ([int(n) for n, _, _ in samples], [float(v) for _, v, _ in samples],
            [float(step) for _, _, step in samples])


def split_gap(motion, distance, xi_groups, chrome_groups, xi_first, chrome_first):
    if xi_groups != chrome_groups or xi_groups < 2:
        return None
    first = xi_first - chrome_first
    return first, motion - distance - first


def smooth_delivery(ticks, distance, motion, step, xi_groups, chrome_groups, mode, gap):
    """Only accept a complete, pixel-mode, single-source calibration."""
    return (xi_groups == chrome_groups == 3 and mode == 0 and gap == (0, 0)
            and step == [120] and motion == [distance] and distance >= 360
            and ticks == [distance // 120])


def measure(binary, args, seconds, plain=False, final=False):
    d = display.Display() if args == LIVE_ARGS else connect()
    try:
        with tempfile.TemporaryDirectory(prefix="bite-chrome-") as profile, \
                application(chrome_command(profile, "both" if final else "single")) as app:
            w = until(lambda: find_browser(d, app.pid), "disposable Chrome window", 12)
            try:
                def conflicts():
                    return tuple(int(subprocess.check_output(
                        [binary, "conflicts", str(win.id)], timeout=2))
                        for win in (d.screen().root, w))

                def delta():
                    match = re.match(r"BiteFixture \d+ (\d+) ", title(d, w))
                    if not match:
                        raise RuntimeError("fixture closed or navigated")
                    return int(match[1])

                if args != LIVE_ARGS:
                    w.set_input_focus(X.RevertToParent, X.CurrentTime)
                    d.sync()
                elif d.get_input_focus().focus != w:
                    subprocess.run(["i3-msg", "-q", f"[id={w.id}] focus"], timeout=2, check=True)
                until(lambda: d.get_input_focus().focus == w, "focus the Chrome fixture", 8)
                time.sleep(0.3)
                before = conflicts()
                with suspend(args, seconds + 8):
                    during = conflicts()
                    with subprocess.Popen([binary, "physical", str(w.id)], text=True,
                                          stdout=subprocess.PIPE) as reader:
                        try:
                            readable = select.select([reader.stdout], [], [], 2)[0]
                            if not readable or reader.stdout.readline() != "ready\n":
                                raise RuntimeError("raw event observer failed")
                            start = delta()
                            target = 720 if final else 360
                            first = None
                            for remaining in range(seconds, 0, -1):
                                if remaining % 5 == 0 or remaining == seconds:
                                    print(("" if plain else "🖱️ ") +
                                          f"Scroll down 3 ticks per mouse over the sample. {remaining}s left",
                                          flush=True)
                                time.sleep(1)
                                amount = delta() - start
                                if amount and first is None:
                                    first = time.monotonic()
                                if first is not None and (amount >= target or time.monotonic() - first >= 12):
                                    time.sleep(0.4)
                                    break
                        finally:
                            reader.terminate()
                            reader.wait(timeout=2)
                        if reader.returncode:
                            raise RuntimeError("raw event observer exited")
                        ticks, motion, step = parse_motion(reader.stdout.readline())
                        groups = reader.stdout.readline().split()
                        distance = delta() - start
                        browser = re.search(r"bursts=(\d+) first=(\d+) mode=(\d+)", title(d, w))
                        smooth = False
                        if browser and start == 0 and len(groups) == len(ticks) == 1 and step[0] > 0:
                            xi_groups, first = groups[0].split(",")
                            chrome_groups, chrome_first, mode = map(int, browser.groups())
                            print(f"Downward groups XI2={xi_groups} Chrome={chrome_groups} deltaMode={mode}")
                            gap = split_gap(motion[0], distance, int(xi_groups), chrome_groups,
                                            float(first), chrome_first)
                            smooth = smooth_delivery(ticks, distance, motion, step, int(xi_groups),
                                                     chrome_groups, mode, gap)
                            if gap is not None and mode == 0 and step[0] == 120:
                                print(f"XI2 minus Chrome first={gap[0]:g} remaining={gap[1]:g}")
                after = conflicts()
                print(f"Busy vertical grabs on root and fixture {before} / {during} / {after}")
                print(f"XI2 downward motion={motion} increment={step}")
                print(f"Scroll sources={len(ticks)} downward ticks={ticks} Chrome delta={distance}")
                if before != (2, 0) or during != (0, 0) or after != before:
                    raise RuntimeError("unexpected grab conflict or incomplete restoration")
                return ticks, distance, smooth
            finally:
                if app.poll() is None:
                    w.send_event(protocol.event.ClientMessage(
                        window=w, client_type=d.intern_atom("WM_PROTOCOLS"),
                        data=(32, [d.intern_atom("WM_DELETE_WINDOW"), X.CurrentTime, 0, 0, 0])))
                    d.flush()
                    app.wait(timeout=5)
    finally:
        d.close()


def matches_baseline(ticks, distance, final=False):
    if not final and ticks == [3]:
        return distance == 360
    return ticks == [3, 3] and distance == 720


def desktop(binary, plain, final=False):
    if list(instances().values()) != [LIVE_ARGS]:
        raise SystemExit("Expected one default imwheel on the active display")
    config = Path.home() / ".imwheelrc"
    saved = hashlib.sha256(config.read_bytes()).digest()
    try:
        result = measure(binary, LIVE_ARGS, seconds=35, plain=plain, final=final)
    finally:
        if list(instances().values()) != [LIVE_ARGS]:
            raise SystemExit("Check imwheel immediately. Restoration unconfirmed.")
        if hashlib.sha256(config.read_bytes()).digest() != saved:
            raise SystemExit("The imwheel configuration changed during measurement")
        print(("" if plain else "✅ ") + "imwheel running, configuration unchanged")
    ticks, distance, smooth = result
    if smooth and not final:
        print("Smooth-scroll baseline passed. Both mice required at acceptance.")
        return
    if not matches_baseline(ticks, distance, final=final):
        raise SystemExit("Physical delivery unconfirmed. Keep the wheel gate open.")
    print("Both mouse baselines passed." if final else "Day-0 baseline passed. Both mice required at acceptance.")
