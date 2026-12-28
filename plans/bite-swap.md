# Session scroller switch

Provide a reversible toggle for the current X11 display. Preserve startup,
the existing imwheel rule and clipboard behavior. Reuse the separate
restarter and keep real desktop verification read-only.

- [x] Reproduce missing command in three Xvfb tests before implementation.
- [x] Add the switcher and install it with the existing build. Use a
  lifetime pipe to restore imwheel when the managed daemon exits.
- [x] Verify five installed switcher tests and four restarter tests,
  ShellCheck, flake8 and wrapped selection pasted into a fresh fish shell.
- [x] Confirm the real dry run imports factor 7 with copying off.

Review covered stale PID checks, unsupported rules, duplicate commands
and interrupted launches. If the watcher and daemon both die, explicitly
start imwheel with bite-swap imwheel. Physical scaling remains unverified.
