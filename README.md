# bite

Day-0 experiments for X11 wheel scaling and selection copying in Blood.
The desktop daemon is gated on physical input measurements. Keep the current
scroller installed. No startup or terminal configuration changes are needed.

## Run the isolated checks

Use Linux with Blood 0.0.25, Clang, a C compiler, X11, XI, XTest and XFixes
development files, Python 3.12 with system python3-xlib, Xvfb, xauth,
xclip, Google Chrome, kitty, xterm, tmux, procps and imwheel. Run from the
checkout as a normal user.

```sh
scripts/check bitenative/src/abi_tests.blood 1
scripts/probe all --details
```

The first command executes the native ABI assertion without DISPLAY and
rejects cached or insufficient results. The second uses disposable displays,
profiles, terminal sessions and selections. Individual suites are wheel,
apps, clipboard, supervisor and live. The live suite rehearses on Xvfb.
Both scripts support --plain and --details.

See [measurements](docs/gates.md), [desktop checks and rollback](docs/smoke-tests.md)
and [the implementation plan](plans/day-0.md). Only the desktop and both probes pause
the real imwheel. Day 0 uses one mouse. Final acceptance requires both. The inventory command is read-only.
