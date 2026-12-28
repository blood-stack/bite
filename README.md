# bite

An experimental Linux X11 daemon written in Blood. It mirrors selected
UTF-8 text from PRIMARY to CLIPBOARD and can add vertical wheel clicks.
One mouse passed a Chrome baseline. Physical amplification and a second
mouse still need testing. **Keep the existing startup entry and imwheel
configuration until those checks pass.**

## Build and observe

Use Blood 0.0.25, Clang, a C compiler and development libraries for X11,
XI, XTest, XFixes and GLib 2. Run as a normal user from this checkout.

```sh
scripts/build
bite --help
bite --dry-run
```

The build installs only `~/.local/bin/bite`. Use `scripts/build --local`
to build into `build/` alone. Dry-run reports wheel decisions and PRIMARY
notifications without reading selected text, claiming ownership, grabbing
buttons, injecting input or starting a control socket. Exit with Ctrl-C.
Use `--plain` for plain output.

## Run and control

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

## Settings and migration

Pass a UTF-8 file with `bite run --config FILE`. These are the defaults.

```ini
factor=1
copy=true
delay_ms=80
limit=4194304
```

Use each key at most once. Blank lines and full-line # comments are allowed.
Factor accepts 1–32, copy accepts true or false, delay accepts 0–2000 ms
and the payload limit accepts 1–4194304 bytes. Changes require a restart.

`bite import-imwheel ~/.imwheelrc` prints a setting for review. The supported
global pattern is `"^.*"` with unmodified Up/Button4 then Down/Button5 and
equal factors. Other patterns and conflicting rules fail. The observed
configuration yields `factor=7`. Try `bite --dry-run --config FILE` first.

At factor 7 the original movement passes through and each whole vertical
increment adds six clicks. Fractions carry until the direction or source
changes. Extra clicks are capped at 64 per event. XTest sources, modified
shortcuts and drags are excluded. Scaling checks for existing wheel grabs
at startup. Never run two accelerators together.

## Verify

The probes also use Python 3.12 with system python3-xlib, Xvfb, xauth,
xclip, Chrome, kitty, xterm, tmux, procps and imwheel.

```sh
scripts/check bitenative/src/abi_tests.blood 1
env -u DISPLAY BLOOD_NO_VERDICT_CACHE=1 blood test --engine native
scripts/probe all --details
scripts/probe daemon --details
```

The first two commands exercise Blood without a display. The last two
use private Xvfb servers. The first probe runs the five feasibility suites,
including a rehearsal called live. The daemon probe builds the product and
an Xvfb-only timing fixture. Only the separate desktop and both probes
pause the real imwheel. See [measurements](docs/gates.md),
[manual tests and rollback](docs/smoke-tests.md) and [plan](plans/day-0.md).
