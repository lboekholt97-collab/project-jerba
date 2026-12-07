# Prioritized backlog

Status: planning only; no application or benchmark harness implemented.

| Order | Phase | Work | Acceptance / dependency |
|---|---|---|---|
| P0-1 | 0 | Approve decisions and narrow scope | Technical lead records acceptance or changes to ADR 0001. |
| P0-2 | 0 | Locate/install Git, uv, Python, Ollama; verify RAM/disk | Versions recorded, local model endpoint reachable, Python environment reproducible. |
| P0-3 | 0 | Initialize Git when authorized; minimal package and test tools | Clean baseline, pinned interpreter, uv.lock; meaningful schema/mock smoke test and Ruff pass. Private remote only when requested. |
| P0-4 | 0 | Build disposable structured-decision benchmark | Fixed fictional cases, schema + semantic validation, explicit metrics; no simulation feature creep. |
| P0-5 | 0 | Benchmark 4B then 8B; optional alternate family | Recorded results meet PHASE_0 gates; choose model by evidence. |
| P0-6 | 0 | Finalize accepted ADRs and milestone contract | Approvals, model results, installation notes, and test commands documented. Phase 0 complete only then. |
| M1-1 | 1 | Deterministic two-inhabitant domain with fake provider | Configurable population; clock, needs, rooms, allowlisted actions and resources tested. |
| M1-2 | 1 | SQLite persistence and recovery | Atomic state/events/activity commits; interrupted and uninterrupted runs converge under recorded decisions. |
| M1-3 | 1 | Private observations and memories | Forbidden rooms, resource details and memories absent from unauthorized inputs; fake private sentinel test. |
| M1-4 | 1 | Scheduler, goals, bounded conversation | Actors progress independently; durations, cooldowns, fairness and call budgets tested. |
| M1-5 | 1 | Ollama adapter, CLI and degradation | Timeouts, malformed JSON, refusals and unavailable provider handled; pause/resume and unload available. |
| M1-6 | 1 | Demo and soak | Acceptance below passes before any five-person or graphical work. |
| Later | 2+ | Five inhabitants, spatial detail, visual world, economy, creation, private website | Re-plan one phase at a time; no implementation authorization implied. |

## First small implementation milestone: M1, two persistent inhabitants

Propose two explicitly fictional profiles initially; real names/traits require a product-owner choice. Two private rooms and one shared room, finite food, hunger/energy/leisure needs, short goals, six action types, and bounded co-located dialogue. Shared provider, separate memories. Terminal status/event view and explicit pause/resume. No web, wallets, crafting or graphics.

Acceptance:

1. A fixed-seed mock run completes 1,000 decision opportunities with no invariant failures. Same recorded decisions reproduce the same state and event order.
2. Both inhabitants pursue activities and exchange a bounded conversation; a later observation retrieves an actual earlier witnessed event.
3. Restart preserves committed clock, needs, location, goal, private memories and in-progress activity. Fault injection before/after commits produces no duplicate resource consumption or missing corresponding events.
4. Permission and private-sentinel tests pass, including errors and retrieved memories. No nonexistent object, illegal room entry, or negative resource quantity can be committed.
5. Invalid JSON, illegal actions, provider timeout and unavailable Ollama produce bounded fallback and recovery without manual intervention or an unbounded queue.
6. A two-hour wall-time local-model soak completes without crashes; fallback <=5%, no unbounded conversations, measured inference budget honored. Report latency, memory, call count and repetition. This is an early gate, not evidence of 24-hour reliability.
7. Normal checks pass without a GPU, network, or Ollama. Real-model evaluations are explicitly selected.

The first implementation slice within M1 is a mock-provider tick/action/SQLite restart test, followed by isolated observations, then real inference. This prevents model variability from hiding persistence defects.
