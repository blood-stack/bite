# Desktop checks and rollback

Start with a disposable X server. Only run the desktop measurement when
ready to focus a temporary Chrome window and briefly pause scrolling
acceleration. Run from the checkout without sudo.

## Isolated run

**Action** Run `scripts/check bitenative/src/abi_tests.blood 1` then
`scripts/probe all --details` and `scripts/probe daemon --details`.

**Expected** One native ABI check and five feasibility suites plus the daemon suite pass. The live suite
is a rehearsal. It expects zero physical inputs in the virtual display.

## Physical baseline

**Action** Run `scripts/probe inventory` to check for a clipboard manager.
With the default imwheel process running on i3, run `scripts/probe desktop`.
Wait for the prompt in the sample. Scroll down three individual detents
with one mouse, one second apart, without modifiers. Avoid moving focus or scrolling elsewhere during the
35-second readiness window. The first downward scroll starts a 12-second
sample within that window, ending early when the target distance arrives. The guard restores imwheel when the test exits or its
deadline expires.

**Expected** Two busy vertical root grabs before and after, zero during.
Day 0 checks three ticks and 360 Chrome units or the independently matched
smooth-motion groups described in the gate record.
For final acceptance run `scripts/probe both` with both mice. Require three
downward ticks each and 720 Chrome units in total. A different delta needs investigation into smooth
scrolling and scale.

**Diagnostic** The probe groups positive scroll events separated by less
than 300 ms. For one source with a 120-unit increment and pixel-mode
Chrome events, matching group counts of at least two allow a comparison.
Read the XI2 minus Chrome gap for the first group and the remaining
groups combined. A zero remainder suggests checking startup and focus
first. A nonzero remainder needs more investigation. The split is
diagnostic only. Never promote a baseline to verified amplification.

## Optional tmux check

**Action** Review [the optional hook](../examples/bite.tmux.conf).
Run `scripts/probe apps --details` and `scripts/probe daemon --details`.
The first checks mouse gestures in both mode tables with disposable
sinks. The second loads both bindings on a private server and exercises
the pipe against the built daemon. For opt-in use, ensure the server
has bite on PATH and the same DISPLAY as the daemon, then source the
example with tmux source-file. This replaces MouseDragEnd1Pane in both
tables. Save the old bindings first and reload them to undo the change.

**Expected** The selection stays highlighted. The binding clears the
status, stops selection, adjusts the cursor at the edges, pipes the
selection and refreshes the status. No live hook is installed by the build.

## Physical scaling still required

The two-mouse baseline measures unmodified delivery only. In a supervised
session with independent imwheel restoration, use a temporary config with
`factor=7` and `copy=false` on a disposable Chrome page. Compare physical
XI2 increments with the original motion plus six synthetic pairs per whole
increment, separately for each mouse. Record fractional movement separately.
Check both directions, bursts, locks, zoom, side buttons, dragging and an
alternate-screen terminal. Stop immediately on recursive input, lost clicks
or a shortcut change. Stop bite before restoring imwheel. Do not run the
baseline probe and bite together.

## Future cutover

**Action** Leave the i3 startup script and .imwheelrc intact until all gates,
physical measurements and acceptance tests pass. Then back them up, stop
only the verified scroller, check for free grabs and test the replacement
in the foreground before changing the single startup entry.

**Expected** One active scroller. On any discrepancy exit the replacement,
restore the original script and 7× configuration, then start imwheel once
if absent. Verify both grabs and normal scrolling before resuming work.

## Session switcher

**Action** Run `scripts/build` first. Exercise the installed commands on a
disposable X server from the checkout.

```sh
env BITE_SWAP="$HOME/.local/bin/bite-swap" xvfb-run -a -s '-noreset -nolisten tcp' python3 -s -m unittest discover -s tests -v
scripts/probe supervisor --details
```

**Expected** Five switcher tests and four supervisor tests pass. A dedicated
imwheel fixture uses no shared PID file. The checks cover option handling,
invalid rules, repeat targets, independent daemons, crash recovery and
startup failure. On a real X11 session running standard imwheel, run
`bite-swap --dry-run` and check the boosted factor before trying the toggle. For a 7× rule,
expect 91.875× with momentum on. Verify the profile with `bite-swap status`.
Use a disposable long page for one detent, a burst and a quick reversal.
Only bursts should glide. Check Ctrl+wheel still zooms normally.
The 7× baseline above uses a separate configuration with momentum off.
Use `bite-swap imwheel` to return to the original scroller.

## BloodBar

**Action** With managed Bite active, scroll one notch each way on the
thermometer and speaker away from their limits. Then scroll in a normal app.

**Expected** Each notch changes the bar by 250 K or five volume points.
No glide follows. Other apps keep their configured acceleration.

## Single-notch Chrome travel

**Action** Run `scripts/probe daemon --details`. On a disposable Xvfb
display, focus the main column of a long page at the top in Chrome. Send
one button-5 pair followed by `printf go | build/bite-measure paced` on
that display. Record both the wheel delta sum and settled scrollY.

**Expected** The fixture adds 16 pairs in groups of 5, 6 and 5. At 120
pixels per tick, expect 2040 pixels including the original. Moving to a
different window after the first batch cancels the remaining clicks.

For high-resolution input, repeat with one 30-pixel wheel event and
`printf go | build/bite-measure quarter` in place of the full detent
and paced fixture. Expect four immediate extra clicks and 510 pixels
total. Check the next fraction responds without waiting for a whole notch.

For the prior 35× profile, use `printf go | build/bite-measure double`
after one original button-5 pair in the same isolated display. Expect
34 additional pairs. At 120 pixels per click the target is 4200 pixels.
Check actual page travel separately from the wheel delta sum.

For the prior 61.25× profile, use `printf go | build/bite-measure smooth`
with one original pair. Expect 60 extra pairs for the first notch and a
7320-pixel target. Compare the number of moving frames and the largest
jump as a share of total travel with the 35× case.

For 91.875×, repeat with `printf go | build/bite-measure boost`.
Expect 90 extra pairs on the first detent and 10920 pixels including
the original. Eight separated detents total 735 pairs with fractional carry.
