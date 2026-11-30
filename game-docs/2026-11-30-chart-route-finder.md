# Chart route finder

On the Atari ST and Amiga galactic and local charts, K plans a route from the actual current system to the system marked by the targeting crosshair. It minimizes the number of hyperspace jumps, assuming the current player hull's full fuel capacity at every stop. Actual fuel is neither consumed nor changed.

The planner performs breadth-first search over all 256 systems in the current galaxy. A link is permitted exactly when the existing jump cost, 4 × floor(sqrt(dx² + dy²)), fits the hull's tank. The equivalent inclusive squared-distance threshold avoids square roots during the search. Equal-hop alternatives are resolved deterministically in ascending system-number order. Coordinates use the game's compressed galactic Y coordinate.

The transient workspace adds 2,068 bytes after the existing variables, without shifting any existing field or changing the commander format. Each system enters a bounded 256-word queue at most once. After discovery, predecessor links reconstruct the path into that same queue, destination first. The search preserves procedural seeds and does not consume gameplay randomness.

Yellow lines use the same projection as each chart. They are clipped to the logical chart rectangle and painted only over black pixels, preserving stars, names, the fuel-range outline and native-resolution Amiga text. Amiga logical pixels use the existing display scaling. Redrawing a local route retains the current map centre and selected target, including an offscreen target.

Selecting another system preserves the planned route and its original endpoint. K toggles an active route off without starting a search or sounding a warning. The next K searches from the current system to the system marked at that moment. Switching charts and recentering the local view preserve the route. Changing the departure system, galaxy seed or hull tank invalidates it; generating a new system or restoring a commander clears it. A failed search leaves no route and uses the existing error sound. The current system itself is a valid zero-hop route. Witch space has no departure system and rejects planning.

K has no other chart action and the route command returns silently outside charts. X retains its existing cockpit pitch control.

## Verification

The native native_chart_route.py fixture compares real 68000 search results with an independent Python breadth-first search across all eight galaxies, multiple tank capacities, disconnected targets and zero-hop routes. It also exercises actual K, F5/F6, D, HOME and W dispatch, route preservation after selection, clear/search toggling, departure-context invalidation, error sound dispatch and procedural-seed preservation.

native_chart_route_pixels.py and check_chart_route.py check all line octants, zero-length lines, clipping at every edge, preservation of existing ink, full galactic/local overlays, offscreen local routes, complete removal with K, fresh searching on the next K and unchanged route geometry after selecting another system. Existing chart distance-key, fuel-range, UI-return and Special Cargo navigation tests cover the surrounding behavior. Emulator runs use private copies on verified hidden desktops.
