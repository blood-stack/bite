# Desktop checks and rollback

Start with a disposable X server. Only run the desktop measurement when
ready to focus a temporary Chrome window and briefly pause scrolling
acceleration. Run from the checkout without sudo.

## Isolated run

**Action** Run `scripts/check bitenative/src/abi_tests.blood 1` and
`scripts/probe all --details`.

**Expected** One native ABI check and five Xvfb suites pass. The live suite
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

**Action** Inspect the disposable [binding](../bitenative/probes/release.conf)
and run `scripts/probe apps --details`. Test both copy-mode and copy-mode-vi.
Keep stop-selection, the edge cursor adjustments and status refresh.
Only after a daemon exists, replace the fixture sink with
`send-keys -X copy-pipe-no-clear 'bite put'` in a private test server.
Load multi-command bindings with tmux source-file.

**Expected** The selection stays highlighted after release. The probe checks
the pipe output and OSC 52 destination independently. No live hook is installed.

## Future cutover

**Action** Leave the i3 startup script and .imwheelrc intact until all gates,
physical measurements and acceptance tests pass. Then back them up, stop
only the verified scroller, check for free grabs and test the replacement
in the foreground before changing the single startup entry.

**Expected** One active scroller. On any discrepancy exit the replacement,
restore the original script and 7× configuration, then start imwheel once
if absent. Verify both grabs and normal scrolling before resuming work.
