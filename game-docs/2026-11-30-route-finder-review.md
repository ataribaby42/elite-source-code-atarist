# Route finder review — Atari ST and Amiga

## Result

No actionable defect or regression was found in the reviewed route finder. No assembly changes were required. This review added regression coverage, a real selected-route screenshot and its manual section, and a feature-list entry.

The reviewed behavior is K to search when no route exists, K to clear an existing route, and another K to search for the currently selected system. Selecting another system preserves the original route.

## Source review

- **Search correctness:** breadth-first traversal visits each system once, so the first discovered destination has the fewest jumps. The full tank comes from the current hull profile. Squared-distance comparisons exactly match the game's integer hyperspace fuel cost, including zero-distance neighbors and inclusive boundaries.
- **Bounds and arithmetic:** all system indices are checked before indexing. Coordinate differences fit signed words; their squares and sum use long arithmetic. A 256-word queue cannot receive more than 256 entries because the origin is marked before expansion and every neighbor is marked before enqueueing. Predecessors always point to earlier discoveries, so reconstruction cannot form a cycle. Native tests exercised fully populated queues.
- **State isolation:** the search restores procedural seeds and its generation counter. It does not use gameplay RNG, consume fuel, move the ship, select a different destination or alter mission/AI state. Its 2,068-byte transient workspace follows existing variables without moving their offsets or extending the commander save format.
- **Lifecycle and controls:** K is chart-only; X no longer dispatches the planner. Mouse selection, D, HOME, W and chart recentering preserve the planned endpoint. A new origin, galaxy, tank capacity or witch-space context invalidates it. The actual commander restore path clears it through system generation. Failed searches leave no route and use the existing warning sound.
- **Rendering:** both platforms use the same route logic and their existing chart projections. Lines are clipped to the chart rectangle and written only over black pixels, protecting stars, labels and the range outline. Amiga uses the existing logical-to-physical pixel handling. Full repaint removes route pixels while retaining the local view centre and selected system.
- **Integration:** the new key cannot replace the hyperspace destination or reserved fuel during a countdown. The renderer preserves its registers, chart-centre scratch values and drawing colour. Existing ship, navigation, delivery and AI routines remain unchanged.

## Runtime verification

Tests executed actual assembled 68000 routines in private emulator copies on verified hidden desktops. Standard ELITE and ELITE_ALT distributions were checked on both platforms. The Amiga test machine used a 68000, Kickstart 1.3, 512 KB Chip RAM and 512 KB Slow RAM; Atari used a 1 MB ST.

| Platform | ELITE scenarios | ELITE_ALT scenarios |
| --- | ---: | ---: |
| Atari ST | 2,242 | 725 |
| Amiga | 2,243 | 725 |
| Total | 4,485 | 1,450 |

All 5,935 scenarios passed. Coverage includes:

- Independent shortest-path comparisons across all eight galaxies, disconnected systems and zero-hop routes.
- Actual fuel capacities of all 13 player hulls, including the 12.5-light-year tank; every reviewed route segment also passed the real FUEL_DISTANCE routine.
- Full queue occupancy, invalid indices, real mouse and key dispatch, repeated F6, other UI pages, countdown preservation and actual commander save/restore.
- Exact pixel checks for every line direction, clipped and entirely offscreen segments, protected map text, unchanged route geometry after a new selection, complete clearing and fresh searching.
- Existing D-key selection and fuel-range tests, UI-to-flight return, player hulls and flight, Special Cargo, faction AI and police behavior, pirate looting, bounty hunters and trader escape.

Fresh standard builds produced byte-identical executables and disk images to those used for these tests. ELITE and ELITE_ALT have identical game executables within each platform; their different artwork was exercised by separate route and pixel tests. The full Amiga display/CPU release matrix and physical hardware timing were outside this review's runtime coverage.

Detailed machine-readable results are retained in each platform's build/chart-route-review-2026-11-30/verification-summary.json.

## Website verification

The manual screenshot is decoded directly from the Atari ELITE_ALT framebuffer and its runtime palette after the real K command. It is stored as docs/assets/atari-route-finder.png. The manual contains a short explanation and an anchor link; index.html#features also describes the planner.

Image dimensions, alternate text, local anchors and resources were checked. Private headless-browser previews verified both pages at desktop and mobile widths. The previously removed steering sentence remains absent. No files on G: were updated.
