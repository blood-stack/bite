# bite

**Select text on X11, paste it with Ctrl+V. Brightness-neutral wheel scaling ships with it, off by
default.**

[Build](#install-and-observe) · [Wheel scaling](#wheel-scaling) · [Verify](#verify) · [Evidence](docs/gates.md) · [Plan](plans/day-0.md) · [License](#license)

Selecting text on X11 fills PRIMARY, not CLIPBOARD, so highlighting a line in a terminal and pressing
Ctrl+V in the browser pastes the previous clipboard. bite copies UTF-8 text from PRIMARY to CLIPBOARD
the moment your selection changes, so the next app just works — no middle-click detour, no extra
copy step. The same daemon can scale vertical scrolling when imwheel is not doing it for you.

![bite running while xclip writes Selected in X11 to PRIMARY and reads it back from CLIPBOARD](assets/select-to-paste.png)
*Both commands ran on a private X11 display; only the first `xclip` command writes text.*

> [!IMPORTANT]
> Wheel scaling is experimental and off by default. One mouse passed a
> [Chrome baseline](docs/gates.md#spaced-one-mouse-result-and-g2-decision).
> Physical amplification and the second mouse still need testing. Keep your
> existing startup entry and imwheel configuration until those checks pass.

## First minute

| Try it | What happens |
|---|---|
| `scripts/build` | Builds and installs `bite` and `bite-swap` in `~/.local/bin`, the restarter in `~/.local/lib/bite`. |
| `bite --help` | The full command surface. |
| `bite --dry-run` | Reports wheel decisions and PRIMARY notifications without reading selected text, claiming ownership, grabbing buttons, injecting input or starting a control socket. Ctrl-C exits. |
| `bite run` | Foreground daemon with automatic copying on and wheel scaling off. |
| `printf '%s' 'disposable sample' \| bite put` | Sends nonempty UTF-8 without NUL bytes through the private local socket; the daemon owns the result after the helper exits. |

`scripts/build --local` builds into `build/` alone, `--details` shows compiler output, and `--plain`
drops symbols. Add `~/.local/bin` to PATH if needed.

## What you can do today

| Action | Command |
|---|---|
| Copy selections automatically | `bite run`, then `bite status`, `bite pause`, `bite resume`, `bite stop` in another terminal on the same `DISPLAY` |
| Put text on the clipboard | `bite put` — pause suspends automatic actions, explicit writes still work |
| Replay a `bite run` session's options | `bite run --config FILE`; every key at most once, `#` comment lines allowed |
| Import an imwheel rule | `bite import-imwheel ~/.imwheelrc` prints a setting for review; try `bite --dry-run --config FILE` first |
| Switch scrollers for this session | `bite-swap status`, `bite-swap --dry-run`, `bite-swap bite`, `bite-swap imwheel`, or `bite-swap` to toggle |
| Keep BloodBar's own wheel handling | bite leaves BloodBar wheel input unscaled and skips momentum there; each notch changes temperature by 250 K or volume by five displayed points |

Selecting text can replace clipboard contents, including sensitive text: only run this in a trusted
X session. Without a clipboard manager, stopping the daemon loses text it owns; with one, graceful
shutdown requests SAVE_TARGETS. See the optional
[tmux binding](docs/smoke-tests.md#optional-tmux-check).

`bite-swap` needs Python 3.10+, Linux pidfds, procps and `/usr/bin/imwheel`, started with the default
imwheel process running. With a 7× imwheel rule it starts bite at **91.875×** (13.125× the imported
factor, maximum 96, momentum on, automatic copying off); switching back restores the unchanged 7×
rule. A separate process watches for bite to exit and restores imwheel, including after a crash; if
both die, use `bite-swap imwheel`. The helper refuses an independently started bite daemon, never
touches login startup or the original configuration, and explicit targets are safe to repeat. Use the
same `DISPLAY` and `XDG_RUNTIME_DIR` each time; `--json`, `--quiet`, `--plain` and `--details` are
accepted. See [isolated checks](docs/smoke-tests.md#session-switcher).

## Configuration

Defaults, in the file passed to `bite run --config`:

```ini
factor=1
momentum=false
copy=true
delay_ms=80
limit=4194304
```

Factor takes eighth steps from 1 to 64, or up to 96 with momentum enabled. Copy and momentum accept
`true` or `false`, delay 0–2000 ms, and the payload limit 1–4194304 bytes. Changes require a restart.
The supported imwheel pattern is a global `"^.*"` with unmodified Up/Button4 then Down/Button5 and
equal factors; other patterns and conflicting rules fail. The observed configuration yields
`factor=7`.

![bite imports a global imwheel rule with matching Up and Down settings and prints factor=7](assets/wheel-import.png)

## Wheel scaling

| Factor | Behaviour |
|---|---|
| 7 | The original movement passes through and each whole vertical increment adds six clicks; fractions carry until the direction or source changes. |
| 8+ with `momentum=true` | Partial movement is scaled as it arrives. |
| 36–64 | Pairs of clicks every 4 ms for an isolated detent. |
| 65–96 | Groups of three at the same interval. Overlapping detents can deliver faster, and the queue holds 64, 128 or 192 clicks by factor, dropping excess input instead of adding lag. |

At 91.875×, eight evenly spaced detents add 727 clicks to the original eight. Direct output is capped
at 64 extra clicks per event; XTest sources, modified shortcuts and drags are excluded. Two or more
detents within 90 ms add a short glide after queued clicks finish: at least 40 ms after the last
detent the daemon adds up to six clicks, then one fewer every 16 ms until stopped. Reversing the
wheel, dragging, pausing, changing devices, or a modifier or different top-level window at emission
cancels the glide. Scaling checks for existing wheel grabs at startup — never run two accelerators
together.

## Tech Stack and Why It Was Chosen

| Layer | Role |
| --- | --- |
| [Blood](bitecore/src) | Keeps configuration, scroll arithmetic and selection timing testable without an X server. |
| [C and Xlib](bitenative/native) | XFixes reports selection changes, XI2 supplies wheel motion and XTest emits extra clicks. |
| [Local Unix socket](bitenative/native/channel.c) | Passes text from short-lived commands to the daemon so it can answer paste requests after the sender exits. |
| [Python and Xvfb](bitenative/probes) | Exercise real X11 clients and clipboard transfers on disposable displays. |

## Install and observe

Use Blood 0.0.25, Clang, a C compiler and development libraries for X11, XI, XTest, XFixes and GLib 2.
Run as a normal user from this checkout.

```sh
scripts/build
bite --help
bite --dry-run
```

## Verify

The probes also use Python 3.12 with system python3-xlib, Xvfb, xauth, xclip, Chrome, kitty, xterm,
tmux, procps and imwheel.

```sh
scripts/check bitenative/src/abi_tests.blood 1
env -u DISPLAY BLOOD_NO_VERDICT_CACHE=1 blood test --engine native
scripts/probe all --details
scripts/probe daemon --details
```

Both scripts accept `--plain` and `--details`. The ABI check takes a test file and a minimum passing
count. The first two commands exercise Blood without a display; the last two use private Xvfb servers.
The first probe runs the five feasibility suites, including a rehearsal called live; the daemon probe
builds the product and an Xvfb-only timing fixture. Only the separate desktop and both probes pause
the real imwheel. See [measurements](docs/gates.md), [manual tests and rollback](docs/smoke-tests.md)
and [plan](plans/day-0.md).

## Limits

- Wheel scaling is experimental: one mouse passed the Chrome baseline, physical amplification and the
  second mouse have not been tested, and both remain off by default.
- Clipboard support is event-driven only; bite does not replace a clipboard manager and loses the
  text it owns when it stops without one.

## License

This repository has no license file. Contact the maintainers about reuse.
