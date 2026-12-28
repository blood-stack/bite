# Day-0 evidence

Use these measurements to decide whether a desktop implementation is safe.
Run the isolated fixtures before any supervised desktop experiment. Keep
identifying window data and payloads off disk outside the disposable fixture.

## G1 · Native ABI

Passed. The installed `blood guide ffi` described the exact symbol grant and
Linux link settings used in `bitenative/package.blood`. The compiler selected
by `workspace.blood` is 0.0.25 (#e480e909). The native test crossed the C
boundary with DISPLAY unset. Returning zero produced a failing assertion
(exit 1), returning one passed (exit 0). A minimum of two rejected the
single-test file (exit 1). See [the plan](../plans/day-0.md) for commands.

## G2 · Wheel routing

The installed X11, XFixes, XI and XTest pkg-config versions were 1.8.7,
6.0.0, 1.8.1 and 1.2.3 respectively (exit 0). The two experimental grab
paths use the same temporary ungrab, XTest injection and regrab sequence
on an isolated server. Server exclusion bounds the replay window between
clients. This is an experiment. Real hardware can arrive during that gap.

| Measurement | Control | Core grab | XI2 button grab |
| --- | ---: | ---: | ---: |
| One upward tick, X client | 1 | 7 | 7 |
| Burst of 30 downward ticks | — | 210 | 210 |
| One downward tick, Chrome vertical delta | 120 | 840 | 840 |
| Chrome wheel events for that tick | 1 | 2 | 2 |

`scripts/probe wheel --details` exited 0. The unfiltered control passed
and both candidate checks initially failed against a missing filter.
Each candidate passed two start, forced kill and recovery cycles. Caps
Lock and Num Lock combinations delivered seven. Ctrl, Shift, Alt, a
button-one drag, horizontal scroll and side buttons passed through unchanged.
The test counted presses and releases. The first unfiltered tick after
each forced termination arrived exactly once.

Google Chrome 159 on Xvfb combined deltas. Event count alone would
underestimate the distance. Ctrl+wheel changed the actual page scale and
the reverse gesture restored it. Neither result proves delivery of XI2
smooth scrolling from physical hardware. Do not select a mechanism yet.

## G3 · Selection matrix

`scripts/probe apps --details` exited 0 with eight checks. These are real
applications running on an isolated X server. Each drag, double click and
triple click produced one, two and three raw button releases respectively.
All selected the intended UTF-8 fixture. The numbers below are XFixes
PRIMARY ownership notifications in one run. They can vary within a drag.

| Client | Drag | Double | Triple | OSC 52 destination |
| --- | ---: | ---: | ---: | --- |
| Chrome 159 | 8 | 1 | 2 | Not a terminal |
| kitty 0.49.2 | 2 | 2 | 4 | CLIPBOARD |
| xterm with window operations enabled | 1 | 1 | 2 | CLIPBOARD with explicit c |
| tmux 3.4 inside kitty | 0 | 0 | 0 | CLIPBOARD |
| tmux 3.4 inside xterm | 0 | 0 | 0 | PRIMARY by default, CLIPBOARD with selectToClipboard |

In each tmux client the two release tables retained the selection and piped
the expected UTF-8 bytes. Word and line gestures populated the tmux buffer.
A terminal window alone cannot tell a future daemon what tmux selected.
The optional release hook in [smoke tests](smoke-tests.md) must be tested
again with a real daemon. Both grab paths also delivered seven mouse reports
to an xterm alternate screen for one downward tick.

## G4 · Clipboard protocol

`scripts/probe clipboard --details` exited 0 with nine checks. The
disposable X clients exchanged INCR in both directions with xclip 0.13.
The 4 MiB inbound transfer used an empty 32-bit size hint. The receiver
checked each chunk against the total limit. Outbound checks used 64 KiB
chunks, a zero-length terminator and a separate reader.

- Confirmed 256 KiB minus one, exact and plus one. Confirmed 4 MiB minus
  one and exact. Rejected an outgoing 4 MiB plus one before ownership.
- Verified TARGETS, TIMESTAMP, UTF8_STRING, TEXT, STRING, text/plain and
  text/plain;charset=utf-8. An unsupported image target was rejected.
- Verified three concurrent readers, five ownership changes, loss during
  INCR, stalled peers in each direction and a successful subsequent read.
- With a fixture manager, SAVE_TARGETS retained the text after owner exit.
  Without a manager it disappeared. The desktop inventory reported no
  CLIPBOARD_MANAGER. The future put command must leave ownership with the
  daemon. The manager fixture exercises the protocol, not a third-party
  desktop manager.

## G5 · Conflicts and restoration

The i3 startup entry invokes the user startup script, which starts imwheel.
The active global `^.*` rule maps unmodified Up and Down to buttons 4 and 5
seven times each. Preserve the exact pair. Reject conflicting directions and
unsupported expressions in any future importer.

`scripts/probe inventory` exited 0. Four XInput slave pointers exposed both
axes, including the two mouse candidates. PRIMARY and CLIPBOARD had owners
on the final inventory. No clipboard manager owned CLIPBOARD_MANAGER.
The inventory never requests their contents.

`scripts/probe supervisor --details` passed twice, including forced caller
death, deadline expiry and mismatched arguments. `scripts/probe desktop`
found two busy unmodified root grabs, zero while paused and two after
restoration. The Chrome window had zero conflicts throughout. This check
covers the relevant buttons and windows only. One default imwheel process
remained. Startup, terminal, tmux and wheel configuration hashes matched.

## Initial decision · G2 remained open

The supervised desktop measurement exited 1. One device generated 59
downward ticks. The first Chrome counter summed both directions (12,930
units), so that sample cannot establish a ratio. A regression test showed
that a down/up pair contaminated the downward counter (240 instead of 120).
The corrected counter passed the regression. The repeat window captured
zero ticks and exited 1. Only one mouse was available.

## One-mouse follow-up

Day 0 now uses a single mouse. Final acceptance still requires both.
The corrected desktop run saw six downward button ticks and 750 downward
Chrome units (exit 1). The Xvfb calibration predicts 720 for six ticks.
The 30-unit difference could be fractional scrolling. The measurement
does not establish that explanation.

The observer now reports XI2 vertical motion and the advertised increment
alongside the discrete count for each source. It ignores ordinary pointer
movement. The follow-up window had no downward events (exit 1). Both live
runs restored the two root grabs and the original imwheel configuration.

## Three-detent desktop result

The user ran `scripts/probe desktop` with one device. It reported three
downward ticks, an advertised XI2 increment of 120, 450 units of positive
XI2 motion and 390 units in Chrome. Both root grabs returned after the
pause. The configuration check passed. The probe rejected the measurement.

| Downward ticks | Button estimate | Chrome | Chrome minus estimate |
| ---: | ---: | ---: | ---: |
| 3 | 360 | 390 | +30 |
| 6 | 720 | 750 | +30 |

The equal differences do not prove a fixed offset. The three-tick run
also had 60 more XI2 units than Chrome units. The totals alone cannot
locate that discrepancy. Do not subtract a constant or relax the check.

The next [physical baseline](smoke-tests.md#physical-baseline) compares
the first group of downward events with later groups. It requires one
device and separated clicks. No candidate filter has run on the real
display. Reserve both mice for final acceptance.

## Spaced one-mouse result and G2 decision

The later desktop run recorded three groups on each side, pixel mode,
510 units of downward XI2 motion and 510 Chrome units. The first-group
gap and the remaining aggregate gap were both zero. Four emulated button
presses at 120 units each account for only 480 units. The discrete test
reported failure. Both root grabs returned and imwheel was restored.

The approved criterion asks for actual Chrome delivery. The discrete-only
assumption missed smooth movement. A separate regression replays the
observed aggregates and requires matching travel, three groups on both
sides, zero split gaps and consistent whole increments. It rejects the
earlier 450/390 run. This passes G2 for development. Prefer additive XI2
motion with fractional carry and exclude XTest sources. Real amplification
and both devices still need acceptance before cutover.

## Product checks on Xvfb

The release build passed 16 daemon tests. The timing fixture ran the
Blood scroll decision and native emission through XFlush 200 times.
The receiving window counted 1,200 presses and 1,200 releases. The p95
was 348,592 ns. This excludes hardware arrival and application rendering.
A separate synthetic-input test delivered ten pairs unchanged.

Idle CPU measured 0.000% over three seconds using Linux schedstat.
Idle RSS was 3,884 KiB. The daemon high-water mark reached 11,648 KiB
during a 4 MiB put and read. This is a single isolated run, not a bound
on concurrent transfers. Four outgoing incremental transfers can coexist.

Tests covered both sides of 256 KiB, 4 MiB and rejection above the limit,
invalid text, abandoned transfers, drag release, rapid PRIMARY changes,
pause and resume, competing ownership, dry-run, restart after forced
termination, tmux and shutdown with and without a manager. A timeout
regression confirmed the last requestor subscription is removed.
The physical acceptance items above remain open.
