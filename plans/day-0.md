# bite Day 0

Prove that a Blood process can operate safely on X11 before selecting a wheel
mechanism or starting the daemon. Keep reproducible checks and sanitized
outcomes here and in [the gate record](../docs/gates.md).

## Scope and decisions

Start from an empty directory with no Git history, upstream or protected
files. Keep raw desktop traces, identifying details and selections out of Git.
Use Blood 0.0.25. Limit native code and descriptors to bitenative. Use fresh
virtual displays for automated input. Live tests require a disposable target
and independent restoration of the existing 7× scroller. Preserve the startup
chain, terminal bindings and user configuration.

## Ordered work

- [x] Initialize main and inspect the installed compiler and X libraries.
- [x] G1. Pin the workspace and execute a native call that must return 1.
  Stop on failure.
- [x] G2. Compare guarded passive grabs and XI2 on Xvfb. Measure Chrome,
  modifiers, dragging, alternate screen, bursts, termination and one physical mouse.
- [ ] At final acceptance, repeat with both mice before cutover.
- [x] G3. Verify selection gestures, release and ownership events, encoding,
  OSC 52 and tmux in each terminal.
- [x] G4. Exercise clipboard targets, bounded INCR both ways, timeout, ownership
  loss and handoff with and without a manager.
- [x] G5. Verify competing owners and grabs and document a reversible cutover.
- [x] Only after all five pass, write the seven cards and freeze shared types.

## Verification and rollback

Record the failing assertion before each implementation, then run the native
tests without DISPLAY and repeat the isolated probes. Follow the manual checks
in [smoke tests](../docs/smoke-tests.md) before any desktop change. Simulated
clicks cannot establish physical delivery. If any gate remains open, record
the smallest next experiment and stop before feature work. Exiting a private
server releases its grabs and selections. Do not install a replacement.

## Progress and review

Bootstrap found no Git repository. `git init --initial-branch=main` returned
0. `blood --version` reported 0.0.25 (#e480e909), exit 0. The initial
compiler pin required a manifest. See the [bootstrap incident](../docs/postmortem/2026-12-28-blood-bootstrap.md).

The approved publication target is the public blood-stack/bite repository
after privacy review. Supervised live tests may temporarily stop imwheel
and replace selections. Preserve terminal selection on copy.

`scripts/check bitenative/src/abi_tests.blood 1 --details` exited 1 with
`0 != 1` on the C stub. With the version set to 1 the same test exited 0.
Raising the minimum to 2 exited 1. `env -u DISPLAY blood check` and
`env -u DISPLAY blood lint` exited 0 with no findings.

## Day-0 delivery

The milestone is `test: verify bite native ABI and X11 feasibility`.
The gate record contains the commands, observed results and limitations.
`scripts/probe all --details` exited 0 with 26 checks across five isolated
suites. G3 used installed applications in Xvfb, with disposable terminal
configurations. G4 used a fixture manager. G5 measured real root grabs.
See [probe recovery](../docs/postmortem/2026-12-28-probe-startup.md).
The first desktop sample with input was directionally ambiguous and the
repeat saw none. G2 remains open. Next run the supervised baseline when
physical input is available. No configuration changes are needed to roll back.

## Deferred acceptance criteria

After all five gates pass, keep seven cards across five waves. Freeze
shared types in the scaffold (8 tests), then isolate config/import (14),
scroll arithmetic (12) and selection transitions (16) in parallel worktrees.
Follow with native integration (8), CLI and daemon (10), then the full live
matrix. Require fresh RED and GREEN via `scripts/check FILE MIN` for at
least 68 feature tests. Day-0 checks do not count toward that threshold.

Keep deterministic matching, arithmetic and generation guards in bitecore.
Invalidate pending reads on selection, owner change, drag or pause. Keep
bounded transfers and signal-safe notification in bitenative. The daemon
drains queued events before waiting for descriptor activity or deadlines.
Use a user-private channel for put, fail clearly without a daemon and
retain ownership after helper exit. Dry-run must avoid grabs, writes and
injection. Verify duplicate selections, pause/resume, restart and forced
termination. Require zero recursion, stuck grabs or broken shortcuts,
decision-to-emission p95 below 1 ms, idle CPU below 0.1%, idle RSS below
10 MiB and a separate peak-transfer measurement before cutover.

## One-mouse baseline

The user approved deferring the second device to final acceptance.
`test: separate one-mouse baseline from final acceptance` updates the
desktop probe and preserves the stricter `scripts/probe both` check.

The one-mouse assertion first failed on [3] and 360. The updated classifier
passed that case and rejected it for final acceptance. The parser initially
failed to import. After implementation `scripts/probe all --details` passed
27 tests, exit 0. The native check, Blood check and lint, and Python lint
passed. The desktop runs exited 1 with six ticks and 750 units, then no
new input. See the gate record. G2 still needs a controlled single-mouse
measurement. Keep the existing scroller active.

## Three-tick measurement and follow-up

The one-mouse test recorded three button ticks, 450 XI2 units and 390
Chrome units. The 120-unit increment predicts 360 from discrete buttons.
The existing rejection stands. The earlier six-tick measurement also
exceeded its prediction by 30. See [gate evidence](../docs/gates.md).

The milestone `test: distinguish initial and later scroll discrepancies`
separates the first group from subsequent motion. The isolated browser
test initially lacked the group fields and the calculation was missing.
After implementation `scripts/probe all --details` passed 29 checks and
`scripts/check bitenative/src/abi_tests.blood 1` passed one. Blood check,
Blood lint and flake8 with a 115-character limit exited 0. The split
needs a physical run with the three clicks spaced one second apart.
G2 remains open. No desktop setting or acceptance threshold changed.

## Development decision and seven cards

The spaced physical measurement had three groups in both streams, four
emulated button presses and 510 units in both XI2 and Chrome. The original
probe rejected a discrete mismatch. The new smooth test first failed
because its predicate was missing. Replaying the actual aggregates passed,
with negative controls for lost motion and the prior mismatch. All five
live probe tests passed on Xvfb. See the gate decision. No cutover yet.

| Wave | Goal and owned files | Done check and commit subject |
|---|---|---|
| 1 | Pin shared Settings and bounds in bitecore/src/types*.blood, record gate evidence | scripts/check bitecore/src/types_tests.blood 8 · feat: establish bite settings and smooth calibration |
| 2 | Parse strict settings and import exact global imwheel rules in bitecore/src/config*.blood | scripts/check bitecore/src/config_tests.blood 14 · feat: parse bite settings and import imwheel |
| 2 | Compute additive clicks with signed carry and guards in bitecore/src/scroll*.blood | scripts/check bitecore/src/scroll_tests.blood 12 · feat: scale physical scroll motion |
| 2 | Model pending selection generations and stale completion in bitecore/src/selection*.blood | scripts/check bitecore/src/selection_tests.blood 16 · feat: guard asynchronous selection reads |
| 3 | X11 events, transfers, deadlines and private socket in bitenative | scripts/check bitenative/src/native_tests.blood 8 plus Xvfb · feat: add X11 and local transport |
| 4 | Dispatch commands and coordinate daemon in bite and scripts | scripts/check bite/src/cli_tests.blood 10 plus integration · feat: run bite commands and daemon |
| 5 | Verify the built binary, document limits and rollback in docs, README and plans | full isolated and physical matrix · docs: record bite acceptance |

Wave 1 RED exited 1 without settings, GREEN passed eight tests.
Wave 2 uses independent branches from this commit. Workers touch only
their paired source and test files. Integration owns this plan.
- Wave 2 selection integrated from 215a45c. The worker recorded RED. The fresh native file check (minimum 16) and integrated suite passed.
- Wave 2 scroll integrated from 69ddb8d. The worker recorded RED. The fresh native file check (minimum 12) and integrated suite passed.
- Wave 2 config integrated from c3cbb5f. The worker recorded RED. The fresh native file check (minimum 14) and integrated suite passed.

## Native transport milestone

The integrated file checks passed 54 config, 29 scroll and 28 selection
tests. The combined native suite passed 128 tests without DISPLAY.
The three isolated worker branches were merged and their worktrees removed.

`feat: add X11 and local transport` adds a poll loop, signal notification,
XI2 motion observation, bounded clipboard conversions, a private socket
and sealed payload descriptors. The native file check failed before the
service existed and passed eight tests after implementation. Strict C
syntax checking and Blood lint passed. Runtime protocol and lifecycle
verification follows with the CLI. No production startup changes.

## Product and acceptance progress

- [x] Waves 1–3 integrated. All seven file checks passed without DISPLAY.
  Settings 8, config 55, scroll 29, selection 28, native 8, ABI 1 and CLI 17.
- [x] Wave 4. CLI tests failed before dispatch existed. Integration reproduced
  oversized factor conversion and conflicting wheel grabs before the fixes.
  Reject out-of-range input before narrowing and refuse busy buttons at startup.
  Four stalled readers reproduced a lingering X subscription. Release it
  after the last transfer ends. The regression and drag-release checks pass.
- [x] Wave 5 isolated checks and documentation. Fresh native tests passed
  146/146. Blood check and lint, strict C syntax, ShellCheck and flake8 passed.
  All five feasibility suites and 16 daemon tests passed on Xvfb. The benchmark
  initially lacked its driver. The finished driver requires a same-user Xvfb
  peer. See [measurements](../docs/gates.md#product-checks-on-xvfb).
  The installed executable matched the build. Import produced factor=7.
  The optional tmux hook loaded in a private server and retained selection.
- [ ] Wave 5 physical acceptance. Only one mouse was available. Complete
  the two-device baseline and measure actual accelerated delivery under
  supervision before switching startup. Keep imwheel enabled until then.

Review covered modifier guards, bounded payloads, managerless shutdown,
dry-run and rollback. No desktop startup, terminal bindings or imwheel
configuration changed. The build installs a command only. Follow
[rollback](../docs/smoke-tests.md#future-cutover) for any future switch.
