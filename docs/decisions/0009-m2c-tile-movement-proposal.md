# M2c proposal for movement within rooms

Status is proposed for technical lead review on 2026-12-08. Implementation requires a separate decision.

[ADR 0007](0007-phase-2-living-world.md) places tile movement at the end of Phase 2. The proposed deliverable is a terminal demonstration in which fictional inhabitants walk around an obstacle, contend for a doorway, and resume a walk after restart. A future Phase 3 observer could display the positions produced by this simulation.

## Proposed increments

1. Define a small fictional fixture with a walkable grid per room, blocked tiles, starting positions and explicit doorway pairs. Validate bounds, walkability, unique starting occupancy and agreement with room connections when loading it. Use a new world version and fresh database for the fixture. Verify existing worlds still load and replay under their original rules.
2. Implement walking as a scheduled engine activity. An inhabitant chooses an allowed destination once. The engine selects a shortest walkable path with a fixed neighbor order and advances one tile per tick. Resolve simultaneous attempts in deterministic scheduler order. If a tile is occupied, keep the actor in place, then retry up to a documented limit and end the walk if still blocked. Check destination-room permission and entry occupancy at the actual crossing. Preserve existing room-level rules for hearing speech, shared meals and giving.
3. Persist position, pending destination, retry state, tick and corresponding events atomically. Show positions and movement outcomes in the terminal. Keep inhabitant-facing destination choices limited to their permitted observations. Use recorded decisions for replay.

## Acceptance evidence

- In a mock-driven fixture, demonstrate an unobstructed walk, a detour, an unreachable destination, a contested doorway and a denied crossing. At every committed step, each inhabitant occupies exactly one walkable tile and no tile holds two inhabitants.
- Interrupt a walk immediately before and after a crossing commit. Resume and compare positions, pending activities and ordered events with an uninterrupted run. Replay must match without model calls.
- Verify that the inhabitant outside a private room receives no interior layout or occupant details in choices, observations or rejection messages. Count provider calls during an accepted multi-tile walk to verify that individual steps require none.
- Run existing M2b social and creative activity regression checks alongside the new fixture. Report M2c movement results separately from the behavioral and timing limits recorded in [M2B.md](../M2B.md).

## Lead decision requested

Approve or revise this headless movement scope, including room-level social reach, one tile per tick, bounded blocking and a fresh versioned world. Review the effects of walking on travel duration, energy cost and scheduled social activities against current rules in the first increment, before adopting movement costs. Graphics and visual assets belong to the separate Phase 3 decision.
