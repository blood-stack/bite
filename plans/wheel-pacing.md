# Consistent wheel distance

- [x] Compare a single detent in Chrome on port 3008 and a plain page.
  Separate total wheel delta from actual page travel.
- [x] Deliver large impulses in bounded batches, preserving half clicks,
  cancellation, BloodBar exclusion and existing momentum.
- [x] Verify native tests, Xvfb, Chrome and the installed managed session.

Keep the 17.5× profile. No site edits. Check delayed travel after reversals
and switching windows. Fall back to bite-swap imwheel if necessary.

The RED check reported missing paced_step. GREEN passed 37 scroll tests,
155 total native tests and 20 daemon checks including window cancellation.
The compiled fixture passed ten Chrome trials. See the
[travel measurements](../docs/postmortem/2026-12-28-short-wheel.md).
The restarted binary matched the build. Physical feel is still open.

## High-resolution wheel follow-up

- [x] Inspect real input increments and replay shorter batch spacing in Chrome.
- [x] Scale fractional reports immediately and check fast roll throughput.
- [x] Rebuild, verify and activate with the managed profile unchanged.

Three new regressions failed before implementation and passed afterward.
The 40 scroll cases include quarters, halves and ten steps 12 ms apart.
Native 158/158 and daemon 21/21 passed. Chrome delivered 510 pixels for
each simulated quarter in ten runs. The installed daemon was restarted.

## Double the managed profile

- [x] Verify the old dry run returned 17.5 and both new 35× tests failed.
- [x] Use five times the imported factor, capped at 35. Shorten delivery
  to 2 ms between batches above 32 queued clicks for factors above 32.
  Keep the existing queue limit, momentum, guards and imwheel rule.
- [x] Check 160 native tests, 22 daemon tests and five switcher tests.
  Confirm the installed 35× session matches the built binary.

All five local Chrome trials traveled 4200 pixels. The plain comparison
page traveled 4200 four times and 3760 once despite receiving 4200 delta
units. Actual travel can vary. Physical feel still requires user testing.

## Smooth the managed profile

- [x] Baseline five Chrome trials at 35× and identify the 20 ms burst.
- [x] Test and implement 61.25×, preserving quarter clicks across detents.
- [x] Compare per-frame jumps and total distance, then verify the restart.
Keep the original imwheel rule, cancellation guards, and bounded queue.

The old parser rejected both 61.25× cases. The new profile passed 162
native tests, 23 daemon checks and five switcher checks. The installed
and running binaries matched. See the short-wheel report for the Chrome
comparison and timing tradeoff. Roll back with bite-swap imwheel.

## Raise managed gain by 1.5×

- [x] Reproduce rejection of 91.875 and the old 61.25 switcher result.
- [x] Support eighth steps, require momentum above 64, and use three
  clicks per 4 ms for isolated boosted detents. Bound the queue at 192.
- [x] Pass 164 native tests, 24 daemon checks and five switcher tests.
  Verify the installed binary and 91.875× status after restarting.

All five local Chrome trials delivered 10920 pixels for the first simulated
notch. Median completion was 266 ms, with large frame jumps in two trials.
Physical feel remains open. The original imwheel rule still imports at 7×.
