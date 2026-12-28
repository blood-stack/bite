# Preserve physical steps on BloodBar

- [x] Confirm the active 17.5× profile, momentum and the i3 frame around each bar.
- [x] Reproduce extra clicks, then block scaling and glide over BloodBar only.
- [x] Test ordinary windows, rebuild, restart and compare executable hashes.

Preserve the desktop profile and original wheel input. Avoid time-based filters
that lose rapid detents. Use bite-swap imwheel to roll back the daemon.

## Verification and review

Milestone `fix: skip wheel acceleration and momentum over BloodBar`.
The regression dropped from 37 presses to one. scripts/probe daemon passed
19 tests, native Blood passed 152, and the isolated swap suite passed five.
Blood check, lint and strict C syntax passed. The local build/fix-bar-scroll
script installed and restarted Bite. Build, install and running SHA-256
matched (c7af188f). The pointer guard identified three live docks. The
managed profile remains 17.5× with momentum. Manual wheel feel is pending.
