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
