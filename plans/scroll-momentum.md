# Faster managed scrolling

- [x] Interpret the requested 2.5× increase relative to the managed
  7× profile. Leave imwheel and standalone defaults unchanged.
- [x] Reproduce missing wheel state, rejected fractional config,
  missing profile status and a 7× dry run before the changes.
- [x] Carry half clicks, cap impulses and integrate a decaying timer
  with selection deadlines. Guard against cross-window emission.
- [x] Run 152 native tests, 18 daemon checks and five swap tests.
  Xvfb counted 33 synthetic pairs for two detents plus three glide
  pairs when the pointer stayed in the window. Moving out suppressed
  the tail. Check, lint, flake8 and strict C syntax passed.
- [x] Rebuild and restart the managed session. Verify the running
  executable matches the build and status shows 17.5× and momentum.

The hardware feel remains unmeasured. A long burst adds at most 21
trailing clicks. Use bite-swap imwheel to return to the prior behavior.
