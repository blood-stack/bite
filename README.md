# bite

**Select text on X11. Paste it with Ctrl+V.**

If you switch between a terminal and a browser, you may have noticed that
highlighting text leaves the regular clipboard unchanged. bite copies UTF-8
text from PRIMARY to CLIPBOARD so you can paste it in the next app without
reaching for the middle mouse button. It can also scale vertical scrolling.

![bite running while xclip writes Selected in X11 to PRIMARY and reads it back from CLIPBOARD](assets/select-to-paste.png)

*Both commands ran on a private X11 display. Only the first xclip command writes text.*

> [!IMPORTANT]
> Wheel scaling is experimental and off by default. One mouse passed a
> [Chrome baseline](docs/gates.md#spaced-one-mouse-result-and-g2-decision).
> Physical amplification and the second mouse still need testing. Keep your
> existing startup entry and imwheel configuration until those checks pass.

## Tech Stack and Why It Was Chosen

| Layer | Role |
| --- | --- |
| [Blood](bitecore/src) | Keeps configuration, scroll arithmetic and selection timing testable without an X server. |
| [C and Xlib](bitenative/native) | XFixes reports selection changes, XI2 supplies wheel motion and XTest emits extra clicks. |
| [Local Unix socket](bitenative/native/channel.c) | Passes text from short-lived commands to the daemon so it can answer paste requests after the sender exits. |
| [Python and Xvfb](bitenative/probes) | Exercise real X11 clients and clipboard transfers on disposable displays. |

## Install and observe

Use Blood 0.0.25, Clang, a C compiler and development libraries for X11,
XI, XTest, XFixes and GLib 2. Run as a normal user from this checkout.

```sh
scripts/build
bite --help
bite --dry-run
```

The build installs `bite` and `bite-swap` in `~/.local/bin` and the restarter in `~/.local/lib/bite`. Use `scripts/build --local`
to build into `build/` alone and `--details` to see compiler output.
Add `~/.local/bin` to PATH if needed. Dry-run reports wheel decisions and PRIMARY
notifications without reading selected text, claiming ownership, grabbing
buttons, injecting input or starting a control socket. Exit with Ctrl-C.
Use `--plain` for plain output.

## Switch between imwheel and bite

Use `bite-swap` to toggle scrolling for this X11 session. Run it again
to switch back. The helper needs Python 3.10+, Linux pidfds, procps and
`/usr/bin/imwheel`. Start with the default imwheel process running.

```sh
bite-swap status
bite-swap --dry-run
```

| Command | Effect |
| --- | --- |
| `bite-swap bite` | Use 13.125× the imported factor (maximum 96), enable momentum and disable automatic copying. |
| `bite-swap imwheel` | Stop the managed bite process and restore imwheel. Also starts imwheel if neither is running. |
| `bite-swap` | Toggle the current scroller. Explicit targets are safe to repeat. |

With a 7× imwheel rule, bite-swap starts bite at **91.875×**. Check the
managed settings with `bite-swap status`. Switching back restores the
unchanged 7× imwheel rule. A separate process watches for bite to exit and restores imwheel, including
after a crash. If both processes die, check status and use `bite-swap imwheel`.
The helper refuses an independently started bite daemon. It leaves login
startup and the original configuration alone. Use the same DISPLAY and
XDG_RUNTIME_DIR each time. Options include `--json`, `--quiet`, `--plain`
and `--details`. See [isolated checks](docs/smoke-tests.md#session-switcher).

## Daily Usage

`bite run` starts in the foreground with automatic copying enabled and
wheel scaling off. Selecting text can replace clipboard contents, including
sensitive text. Only use it in a trusted X session. In another terminal on
the same DISPLAY, use `bite status`, `bite pause`, `bite resume` or `bite stop`.
Pause suspends automatic actions. Explicit writes still work.

```sh
printf '%s' 'disposable sample' | bite put
```

The helper sends nonempty UTF-8 without NUL bytes through a private local
socket. The daemon owns the result after the helper exits. Without a
clipboard manager, stopping the daemon loses text it owns. With a manager,
graceful shutdown requests SAVE_TARGETS. See the optional
[tmux binding](docs/smoke-tests.md#optional-tmux-check).

## CLI settings and imwheel migration

Pass a UTF-8 file with `bite run --config FILE`. These are the defaults.

```ini
factor=1
momentum=false
copy=true
delay_ms=80
limit=4194304
```

Use each key at most once. Blank lines and full-line # comments are allowed.
Factor accepts eighth steps from 1 to 64, or up to 96 with momentum enabled. Copy and momentum accept true or false.
Delay accepts 0–2000 ms
and the payload limit accepts 1–4194304 bytes. Changes require a restart.

`bite import-imwheel ~/.imwheelrc` prints a setting for review. The supported
global pattern is `"^.*"` with unmodified Up/Button4 then Down/Button5 and
equal factors. Other patterns and conflicting rules fail. The observed
configuration yields `factor=7`. Try `bite --dry-run --config FILE` first.

![bite imports a global imwheel rule with matching Up and Down settings and prints factor=7](assets/wheel-import.png)

At factor 7 the original movement passes through and each whole vertical
increment adds six clicks. Fractions carry until the direction or source
changes. Direct output is capped at 64 extra clicks per event. XTest sources, modified
shortcuts and drags are excluded. Scaling checks for existing wheel grabs
at startup. Never run two accelerators together.

At 91.875×, eight evenly spaced detents add 727 clicks to the original eight.
With `momentum=true` and a factor of 8 or more, bite scales partial movement
as it arrives. Fractional clicks carry forward.

At factors of 36–64, bite sends pairs of clicks every 4 ms for an isolated
detent. At 65–96 it sends groups of three at the same interval. Overlapping
detents can trigger faster delivery. The queue holds 64, 128 or 192 clicks
depending on the factor. Excess input is dropped to limit delayed scrolling.
Two or more detents within 90 ms add a short
glide after queued clicks finish.
At least 40 ms after the last detent, the daemon adds up to six clicks, then one fewer every 16 ms
until stopped. Reversing the wheel, dragging, pausing, changing devices,
or a modifier or different top-level window at emission cancels the glide.
Standalone `bite run` keeps momentum off unless configured.
Bite leaves BloodBar wheel input unscaled and skips momentum there. Each notch
changes temperature by 250 K or volume by five displayed points.

## Verify

The probes also use Python 3.12 with system python3-xlib, Xvfb, xauth,
xclip, Chrome, kitty, xterm, tmux, procps and imwheel.

```sh
scripts/check bitenative/src/abi_tests.blood 1
env -u DISPLAY BLOOD_NO_VERDICT_CACHE=1 blood test --engine native
scripts/probe all --details
scripts/probe daemon --details
```

Both scripts accept `--plain` and `--details`. The ABI check takes a test
file and a minimum passing count. The first two commands exercise Blood
without a display. The last two
use private Xvfb servers. The first probe runs the five feasibility suites,
including a rehearsal called live. The daemon probe builds the product and
an Xvfb-only timing fixture. Only the separate desktop and both probes
pause the real imwheel. See [measurements](docs/gates.md),
[manual tests and rollback](docs/smoke-tests.md) and [plan](plans/day-0.md).

## License

This repository has no license file. Contact the maintainers about reuse.
