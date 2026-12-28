# Probe startup on a fresh X connection

The control delivered one click. Both candidate filters exited before ready
and the read-only inventory returned 2 before examining any devices. No grab
or input reached the real display. The incident lookup for
`XIGetClientPointer Xvfb grab failed` had no relevant result or registered
fix. Check the installed XI2 contract for a client without an explicitly
assigned pointer, then repeat the isolated control and candidate runs.

After querying enabled master pointers directly, inventory exited 0 and
the XI2 test passed. The next client immediately after the control received
`ConnectionClosedError` during setup. Investigate the Xvfb reset between
clients with the X server's documented `-noreset` option. The client was
still opening its connection, before any passive-grab assertions ran.

After both Chrome measurements completed, a temporary profile still had
writers during cleanup. Removing its Default directory raised errno 39.
The counts were available but cleanup failed. Close the fixture gracefully
and wait for its process before removing this disposable profile.

The isolated runner now uses one enabled master pointer, refuses ambiguous
masters, and passes `-noreset` to Xvfb. The inventory and all three X client
checks passed. The incident search for `Xvfb ConnectionClosedError noreset`
had no matching remedy. Searching `Chrome Directory not empty profile`
found guidance about process identity, but no matching repair. Sending
WM_DELETE_WINDOW and waiting for Chrome to exit before profile cleanup
preserved both sevenfold deltas and allowed the full check to exit 0.

The first terminal matrix exposed three independent fixture issues. During
Chrome startup a temporary X window disappeared between enumeration and
property lookup (BadWindow). The unescaped tmux command separator ran the
second action during binding, outside copy mode. Kitty's triple click returned
a word after an earlier double click. Check fresh click groups, escape the
separator inside the binding, and handle transient windows during discovery.
No live clipboard or terminal was involved.

The search for `tmux not in a mode BadWindow triple click selection` matched
`local-tmux-binding-command-transport`. Its scoped source-file remedy applies
to the tmux 3.4 command split. It does not cover the disappearing X window
or establish how a terminal groups close clicks.

Using a scoped binding file, ignoring only BadWindow during discovery and
spacing distinct gestures resolved those three issues. On the next run
both terminal selections survived release in both tables. Direct OSC 52
worked on both clients. A tmux write reached kitty but timed out in xterm.
Compare the installed terminal capability and the clipboard selection used
by the explicit tmux write. Keep changes in the disposable server only.

An isolated tmux write on xterm matched PRIMARY and missed CLIPBOARD.
Its terminfo Ms capability has a variable selection parameter. An attempted
tmux capability override still missed CLIPBOARD. The xterm resource for
routing the default selection needs an isolated check. Kitty worked without
an override. No live settings changed.

Selecting the xterm resource `selectToClipboard:true` for the explicit test
routed the write to CLIPBOARD. A separate default-resource test still
requires PRIMARY. All eight application tests passed. The first external
xclip transfer rejected its INCR header before reading any chunks. Inspect
only the format and element count, and retain the hard payload limit.

The lookup for `xclip INCR lower bound` had no related remedy. xclip 0.13
sent a 32-bit INCR property with zero elements. Accepting an omitted hint
and continuing to bound every chunk passed all nine clipboard probes.

The first restarter run reported four tests passing but printed a child
error after forced caller death. The test cleaned up as soon as it saw
the replacement, before the independent guard's stability check. The
`imwheel supervisor cleanup race` search found no applicable remedy.
Require the test to observe the independent process exiting before cleanup.

A separate experiment ignored SIGTERM in the restarter. The new foreground
imwheel inherited SIG_IGN and the isolated cleanup timed out. This regression
affected only the virtual display. Check signal dispositions and restore the
normal child signal behavior before any desktop test.

The lookup for `SIGTERM ignored child imwheel` found no related remedy.
A caught handler resets at exec. The guard uses caught handlers and the
forced-death test now waits for the guard's process descriptor. Two complete
runs of `scripts/probe supervisor --details` passed all four cases each,
including cleanup, with no child errors. This covers the foreground fixture.
A separate live check must confirm the desktop daemon returned.

The desktop rehearsal under Xvfb confirmed the root conflicts went from
two to zero and back. On the desktop, Chrome discovery encountered a
string-valued title before any pause. One original imwheel still ran.
The Xlib encoding search found no applicable match. Compare the Python
bindings in the isolated and desktop environments and handle both property
representations before rerunning.

The system Python binding returns bytes and the user binding can return
strings. The runner uses the system binding and accepts either form.
The desktop probe then measured restoration successfully. On another
attempt the fixture did not receive focus within eight seconds. The
guard had not paused imwheel. Request focus only for the verified fixture
window and continue requiring that exact focus before measurement.

The scoped focus probe succeeded. The i3 lookup covered workspace behavior
rather than this timing issue. One physical mouse produced 59 downward
ticks and Chrome reported 12,930 units across both directions. These cannot
be compared directly. The wheel lookup had no applicable remedy. Group the
browser measurement by direction and compare only downward traffic.

A down-then-up regression measured 240 instead of 120 before the change.
Tracking the two totals separately fixed the regression and all 26 Xvfb
tests passed. The next desktop window recorded zero ticks. The physical
comparison remains unresolved until measured with deliberate detents.
