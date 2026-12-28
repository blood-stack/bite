"""Disposable terminal child. The runner controls its private directory."""
import base64
import os
from pathlib import Path
import re
import sys
import time
import tty

base = Path(sys.argv[1])
sample = "alpha café beta gamma"
rows = os.get_terminal_size()
(base / "size").write_text(f"{rows.lines} {rows.columns}")
if "alternate" in sys.argv:
    tty.setraw(0)
    sys.stdout.write("\033[?1049h\033[?1000h\033[?1006h")
    sys.stdout.flush()
    with (base / "buttons").open("wb", buffering=0) as output:
        buf = b""
        while True:
            buf += os.read(0, 4096)
            matches = list(re.finditer(rb"\033\[<65;\d+;\d+M", buf))
            if matches:
                output.write(b"x" * len(matches))
                buf = buf[matches[-1].end():]
            buf = buf[-80:]
else:
    sys.stdout.write("\033[2J\033[4;1H" + sample)
    sys.stdout.flush()
    for _ in range(1200):
        if (base / "osc").exists():
            (base / "osc").unlink()
            payload = base64.b64encode(sample.encode()).decode()
            sys.stdout.write("\033]52;c;" + payload + "\a")
            sys.stdout.flush()
        time.sleep(0.05)
