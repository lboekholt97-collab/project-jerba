# M2c proposal for movement within rooms

Current status: accepted by the technical lead on 2026-12-08 with the amendment:
"dont block each other. It's not an important part. The important part is the simulation."
Inhabitants can share tiles and pass through each other, including at doorways. Static blocked
tiles and room permissions still apply. New runs use explicit `rules_version: m2c-2` in the
M2c configuration. Historical configurations without that field and existing `m2c-1`
checkpoints retain their original blocking rules for exact replay. Start a new database for
the amended fixture; do not silently change the rules of an existing run. This accepts the
headless M2c milestone with that scope change; it does not authorize Phase 3, push or merge.

## Original authorization and implementation record

Status: implementation authorized by the technical lead on 2026-12-08 with the instruction
to take commit `f19b395`'s handoff and implement it. Acceptance remains subject to evidence below.
The authorization covers all four headless M2c increments and their stated defaults: one tick
per successful step or blocked attempt, three consecutive blocks, normal elapsed needs decay
and extra walking energy only on successful steps. In the demo that extra cost is one energy
per step, inherited from M2b configuration. Legacy travel durations remain unchanged; M2c
replaces them with the actual number of tile steps plus the doorway crossing. Social reach
remains room based. Graphics and later phases require separate approval.

[ADR 0007](0007-phase-2-living-world.md) places tile movement at the end of Phase 2. The proposed deliverable is a terminal demonstration in which fictional inhabitants walk around an obstacle, contend for a doorway, and resume a walk after restart. A future Phase 3 observer could display the positions produced by this simulation.

## Proposed increments

1. Define a small fictional fixture with a walkable grid per room, blocked tiles, starting positions and explicit doorway pairs. Validate bounds, walkability, unique starting occupancy and agreement with room connections when loading it. Use a new world version and fresh database for the fixture. Verify existing worlds still load and replay under their original rules.
2. Implement walking as a scheduled engine activity. An inhabitant chooses an allowed destination once. The engine selects a shortest walkable path with a fixed neighbor order and advances one tile per tick. Resolve simultaneous attempts in deterministic scheduler order. If a tile is occupied, keep the actor in place, then retry up to a documented limit and end the walk if still blocked. Check destination-room permission and entry occupancy at the actual crossing. Preserve existing room-level rules for hearing speech, shared meals and giving.
3. Persist position, pending destination, retry state, tick and corresponding events atomically. Show positions and movement outcomes in the terminal. Keep inhabitant-facing destination choices limited to their permitted observations. Use recorded decisions for replay.

## Acceptance evidence

- In a mock-driven fixture, demonstrate an unobstructed walk, a detour, an unreachable destination, a contested doorway and a denied crossing. At every committed step, each inhabitant occupies exactly one walkable tile and no tile holds two inhabitants.
- Interrupt a walk immediately before and after a crossing commit. Resume and compare positions, pending activities and ordered events with an uninterrupted run. Replay must match without model calls.
- Verify that the inhabitant outside a private room receives no interior layout or occupant details in choices, observations or rejection messages. Count provider calls during an accepted multi-tile walk to verify that individual steps require none.
- Run existing M2b social and creative activity regression checks alongside the new fixture. Report M2c movement results separately from the behavioral and timing limits recorded in [M2B.md](../milestones/M2B.md).

## Lead decision requested

Approve or revise this headless movement scope, including room-level social reach, one tile per tick, bounded blocking and a fresh versioned world. Review the effects of walking on travel duration, energy cost and scheduled social activities against current rules in the first increment, before adopting movement costs. Graphics and visual assets belong to the separate Phase 3 decision.

## Handoff for a coding model

Start implementation only after the lead records approval. Give the coding model one task below at a time. Each task assumes the preceding task's checks passed. Include this ADR, AGENTS.md and the named files in its context. Ask it to report changed behavior, files and checks actually run before moving on.

### 1. Load a tiled world

Read `tests/fixtures/m2b_demo.json`, `engine/configuration.py`, `domain/world.py` and `adapters/sqlite/store.py` under the existing package layout (`src/jerba` for Python files). Introduce a fictional `config/worlds/m2c_demo.json` using version `m2c` and rules version `m2c-1`. Define width, height, blocked coordinates, starting positions and one paired doorway per connected room pair. Use zero-based integer coordinates with x increasing east and y increasing south. Keep tile data optional for historical configurations and required for M2c. Search for every use of `M2B_VERSION`, including in items, living and cognition, so the new version inherits all three behaviors.

Done when the fixture round-trips through a new Store and tests reject a blocked start, duplicate start, out-of-bounds doorway and missing reverse connection. Load a historical configuration and checkpoint through the same public entry points.

### 2. Find the next tile

Add pure grid routing beside `domain/routes.py`. Use breadth-first search over static walkable tiles, visiting north, east, south, west in that order. Resolve live occupancy when executing a step. Keep the existing room-routing function for selecting neighboring rooms.

Use this exact test room (three columns by three rows). Start at (0,1), block (1,1), place the exit at (2,1). Expect (0,0), (1,0), (2,0), (2,1), followed by crossing to the paired entry tile. Blocking (0,0) and (0,2) as well must make the exit unreachable. Run the routing tests before changing the scheduler.

### 3. Execute a walk through the existing move action

Read `engine/actions.py`, `engine/simulation.py`, `engine/turn.py` and `engine/observations.py`. Keep the model contract small. For an offered neighbor named plein, the entire proposal is `{"kind":"move","target":"plein"}`. The engine derives the exit, path and entry tile. The first demonstration exercises walking inside a room on the way to its exit. Arbitrary tile selection would require a subsequent scope decision.

Proposed defaults for lead review: each successful step, including the crossing, takes one tick, replacing legacy room travel duration in tiled worlds. Use normal elapsed-time needs decay and charge extra walking energy only for successful steps. On occupancy conflict, stay put for that tick and retry on the next tick. End after three consecutive blocked attempts; reset the count on progress. Process actors due together in the scheduler's existing sorted actor order. Recheck access and occupancy before crossing. Emit one terminal movement outcome, with a generic actor-facing failure on denied or blocked entry. Only successful arrival may satisfy a visit goal.

Today `prepare` advances to one due time and expects an idle actor. A tile step can leave everyone busy. Advance through successive due times until a real decision is due, refreshing timed social state and other scheduled effects at each due time. Use the same deterministic logic for consultation, commit and replay. Preserve elapsed-time arithmetic for actors doing other activities.

Done when a mock-driven test verifies tick-by-tick detour, contested entry, bounded blocking, expiry of an invitation during travel, and energy on both moving and blocked ticks. Count calls by actor so another inhabitant's legitimate decision does not count against the walker. After the accepted move, the walker needs zero provider calls until arrival or failure. Verify private interior details are absent from its observation, serialized model input and rejection feedback.

### 4. Recover a walk and show the result

Read `Store.step`, `Store.submit`, `Store._transition`, `cli/soak.py`, `cli/app.py` and `tests/test_persistence.py`. Reuse the decision transaction and its before/after commit fault hooks. A decision may include several elapsed ticks. Save the pending walk and its progress whenever that transaction commits. For the restart fixture, schedule a second actor's decision midway through the walk and another at the crossing so each boundary is observable.

Inject each fault, reopen the database, and retry the same stable request ID. Compare final positions, activities, needs and ordered events with an uninterrupted control. Replay the recorded decisions into a fresh copy of the fixture and compare again. Include a duplicate request check for exactly one crossing. In the administrator terminal show actor, room, coordinates and movement outcome. Document a runnable mock demo using the existing CLI.

Finish with `uv run ruff check .`, `uv run ruff format --check .`, `uv run pytest -p no:cacheprovider --basetemp data/<fresh-directory>` (substitute a new directory name), and `git diff --check`. Include legacy persistence, architecture and M2b social/creative tests in the full run. Report results against backlog item M2c.

## Implementation evidence — 2026-12-08

All four tasks are implemented on `feat/m2c`. Loading checks passed before grid routing;
the 12 loading/routing tests passed before scheduler changes. The final suite passes 381
tests, including 30 M2c tests and legacy architecture, persistence and M2b regressions.
Ruff lint/format and diff checks pass. Hard process exits before/after commits at ticks 2,
4 and 5, stable-ID retries and recorded-decision replay match the uninterrupted control.
The 1,000-decision M2c mock run preserves tile invariants and replays state and events exactly.
The CLI demo ran 80 decisions, then reopened and resumed for 20; replay matches at tick 87.
See [M2C.md](../milestones/M2C.md) for commands, costs and limits. These are mock-based implementation
results, not lead acceptance, real-model movement measurements or Phase 3 authorization.

The acceptance amendment above supersedes the original actor-collision, unique tile occupancy
and three-block requirements for new runs. Original blocking behavior remains regression-tested
only for historical replay; it is not the intended behavior for the accepted current fixture.

The amendment passes 385 tests, including 34 M2c tests, Ruff lint/format and diff checks.
A fresh 100-decision mock demo reopened after decision 80, reached tick 83 and replayed
exactly: 50 completed walks, no occupancy waits or movement failures. Both existing
`m2c-1` demo databases still replay exactly. No real-model run or new soak was performed.
