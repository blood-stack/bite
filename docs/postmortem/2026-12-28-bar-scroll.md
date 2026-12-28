# Excessive scrolling on bar

The managed Bite session adds 16 or 17 wheel clicks per detent, plus momentum.
That makes the bar's discrete temperature and sound controls jump. Lookup for
“Bite scroll amplification” found no relevant remedy. Check the emission guard
on direct and i3-framed BloodBar windows, keeping normal app scaling intact.

The emission guard previously checked only pointer masks and window changes.
One original press plus the test's two-detent impulse and glide produced
37 presses in both fixtures. The guard now checks the BloodBar class at
input and emission, looking through i3 frames. Both fixtures received one
press. Ordinary glide delivery still passed. All three live docks matched.
The managed daemon was rebuilt and restarted. Physical feel remains untested.

The swap suite requires its private Xvfb display. Its safety check rejected
a bare invocation. All five tests passed inside Xvfb.

A repeat live pointer probe matched only one of three hardcoded positions.
Check actual pointer and frame IDs before interpreting an unmatched position.
After synchronizing the warp and logging coordinates, all three frame IDs
matched the live window tree. The transient mismatch remains unexplained.
