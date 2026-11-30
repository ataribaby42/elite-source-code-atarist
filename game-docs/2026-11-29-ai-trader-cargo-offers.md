# AI trader cargo offers

Both enhanced platforms use the same behavior, implemented independently in their source trees.

## Eligibility and lifetime limits

| Trader model | Maximum decisions per lifetime |
| --- | ---: |
| Cobra Mk I | 3 |
| Cobra Mk III | 5 |
| Python | 6 |
| Anaconda | 8 |

Both the trader faction and a listed model are required. Pirates, bounty hunters, police, aliens, Shuttle/Transporter, escape capsules and mission ships do not receive this behavior. Launch, docking and other protected scripted movement are not interrupted by an offer.

## Decision and reset

A newly created trader starts with an armed decision gate. Its first survived damaging laser or missile hit queues one decision for its next AI turn. The attacker may be the player or another AI ship. Multiple hits before that turn coalesce into one decision and retain the first hit's player/AI attribution.

The decision consumes one lifetime attempt and has a 50% chance to release one random ordinary cargo container. A failed roll or a full object pool consumes the decision without a retry. Later hits, a different attacker, a target change or quiet flight do not rearm it.

The gate rearms when a pirate accepts the offer and the trader enters escape. Since the 2026-11-30 update, a successful drop triggered by a player hit also starts escape and rearms the gate without requiring anyone to accept or collect the container. The first new survived damaging hit can then queue the next decision, subject to the lifetime limit. These limits are decision budgets, not guaranteed numbers of dropped containers. An AI-only offer still requires pirate acceptance.

The container starts behind the donor hull, has a random direction and speed 1–2, and uses ordinary commodity selection and pickup handling. A successful release reduces the donor's remaining wreck-canister maximum when it is nonzero. A zero wreck-canister maximum does not disable an offer.

## Pirate acceptance and escape

Nearby eligible pirates currently attacking this donor each receive a 50% acceptance roll in object-slot order. The first acceptance reserves the exact container lifetime and ends the scan. Pirates already collecting, at capacity, outside the search range or attacking another target are skipped.

An accepting pirate uses the existing one-container collection mode. It independently has a 50% chance to send one of the ten existing cargo acknowledgments at acceptance, addressed to the trader without player-recipient highlighting. Cosmetic radio randomness does not change the gameplay rolls.

The trader immediately stops firing, clears its combat target and steers away from the accepting pirate. It does not automatically acquire another target during this escape. The escape reference includes a lifetime serial, so a removed or recycled pirate slot cannot redirect it.

If the triggering hit came from the player and no pirate accepts the actual drop, the trader instead clears player hostility and steers away from the player's current position. The player does not need to scoop the container. Player missile ownership comes from the missile's gameplay logic before detonation, independently of radio identity, Scrambled ID or cloaking. Existing pirate acceptance and reservation still run normally in a mixed encounter; an accepting pirate remains the escape reference.

A new hit or launched missile threat from any attacker ends this escape and restores the existing reaction path. A threat alone does not consume a new cargo decision; a survived damaging hit does. Already-fired missiles remain in flight. Other attackers continue their own combat decisions.

The collector resumes ordinary combat after collecting or losing the offered barrel. Accepting AI cargo does not manufacture anger toward the player. Existing player cargo offers retain their original behavior. Police and bounty-hunter faction targeting remain unchanged, including attacks on pirates collecting cargo.

## Implementation and verification

Each object has twelve additional transient bytes for the attempt count, decision gate and validated escape reference. Creation clears them even after parent copying or slot reuse. The player extension adds no object fields: `trade_threat = -1` records a queued player hit or a player escape; zero means no reference, and a positive pointer requires the stored NPC lifetime serial. The escape routine handles the player sentinel before any pointer dereference. Model headers and commander save formats are unchanged.

Native regression tests are `native_trader_cargo.py`, `native_trader_player_flee.py`, `native_trader_cargo_radio.py` and `native_trader_cargo_render.py` in each platform's `tests` directory. They cover the complete 100-outcome gameplay probability ranges, lifetime limits, both escape/reset paths, multiple attackers, missiles, full object pools, reused lifetimes, police targeting, radio identities and rendered text. Player escape checks also cover the reported Anaconda military-laser hit, active gun shutdown, physical separation from both initial headings, and movement of the player origin.

The original verification reports are retained under each platform's `build/trader-cargo-2026-11-29` directory; the player-escape update is verified under `build/trader-player-flee-2026-11-30`. Tests use the standard ELITE and ELITE_ALT images on verified private hidden emulator desktops; this is native regression testing, not a manual long-duration playthrough or a full Amiga release-matrix run.
