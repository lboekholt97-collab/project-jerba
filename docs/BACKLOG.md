# Prioritized backlog

Current delivery: **M2c accepted with pass-through inhabitants** by the lead on 2026-12-08.
The lead prioritizes simulation over actor collisions: new `m2c-2` worlds permit shared tiles,
including doorways. Walls and permissions still apply. Original `m2c-1` runs keep their rules
for replay. See [ADR 0009](decisions/0009-m2c-tile-movement-proposal.md) and [M2C.md](milestones/M2C.md).
The original implementation passed 381 tests; the accepted amendment passes 385 tests
(34 M2c tests), Ruff lint/format and diff checks. Commands and evidence are in the guide.
**M3a local observer** authorized on 2026-12-08 and implemented for lead review.
See the [viewer guide](milestones/M3A.md) and [scope decision](decisions/0010-phase3-observer-proposal.md).
Further phases, pushes and merges require separate authorization.

Previous M2b delivery checkpoint:

**M2b implemented**, all six steps approved by the lead on 2026-12-07
([ADR 0008](decisions/0008-m2b-time-leisure-social.md)). Dutch world language, gifts, deterministic
day/time and leisure, bounded per-partner conversation history, invited shared meals, unique
drawings/beats/paper crafts and safe SVG/WAV/gallery exports are built. Guide: [M2B.md](milestones/M2B.md).
349 tests passed, including 1000 mock decisions/replay and interrupted start/completion/meal
transactions. Real-model atelier: 12 decisions + 5 design calls, 0 failures, 3 finished works.
Seeded dialogue: 24/24 Dutch, 0 failures, p95 1732 ms (proposed 1177.2 ms goal NOT met),
16 distinct texts; repetition and invented claims remain. Seeded meal: model accepted,
2 food units consumed, replay equal. No long-run or general behavioral-quality claim.
The lead requested that delivery integrated into main; at that checkpoint M2c and later work
were unapproved. The subsequent M2c authorization is recorded above.

Historical M2a implementation checkpoint (superseded by this delivery):

Current increment: **M2a**, approved on 2026-12-07; see
[ADR 0007](decisions/0007-phase-2-living-world.md) and [M2a guide](milestones/M2A.md). Implementation on
feat/m2a is complete: item kinds, containers with owners, inventories, households granting room
access, take/put/eat-from-inventory, eating threshold, per-edge travel times, extra energy for
moving, deterministic restock, "leaving means away", invitations to someone briefly busy, routes
through permitted rooms, a plain-language prompt summary, an inventory- and route-aware needs
policy, and a replay-based report (offered vs chosen per action, food over time, hunger at eating,
conversations per pair). M1 worlds and prompts are unchanged.
Checks run by the agent on 2026-12-07: `ruff check .`, `ruff format --check .` and
`git diff --check` pass; `pytest` 305 passed (241 existing, 64 new) with mocks and a fake HTTP
transport, `--basetemp` outside the default temp folder and the pytest cache disabled
(both fail on this machine's permissions).
Real model: one agent smoke run of 20 decisions with `qwen3:8b` on a scratch database (0 failures,
all accepted, prompt max 1034 tokens); it exposed a misleading summary for invitees, now fixed.
Real-model follow-up: a roughly 10-minute rehearsal demonstrated conversations and sustained
food supply (acceptance 5). The shortened soak with restart has 302 decisions, 276 model calls,
zero failures/rejections, matching replay and restart at tick 35; free RAM >=6846 MB and GPU
<60 C. The two sample files cover 273 seconds, not the lead's estimated 15 minutes. The lead
decided not to run longer; the 120-minute criterion is not met. See M2A.md and ADR 0007.
M2a closure remains the lead's decision. ADR 0008 proposes M2b, starting with Dutch dialogue;
no M2b implementation is authorized. No push, PR or merge is authorized.

Previous checkpoint: **M1 closed with recorded deviations** by the technical lead on 2026-12-07;
see [ADR 0006](decisions/0006-m1-closed-with-deviations.md). Infrastructure and performance are
accepted. Not demonstrated with the real model, and carried into Phase 2 as requirements:
a conversation (acceptance 2), restart as a soak step (3) and the two-hour soak (6).
Agent analysis by replaying the 874 recorded soak decisions (replay reproduced tick 915,
needs, locations and all 1780 events exactly): food ran out at tick 226 of 915 (15 of 24 model
`eat` choices at hunger 0); `invite` was offered in 30 of 830 model decisions because the other
inhabitant was usually mid-`move`; when offered, the model chose `move` 27 times and `eat` 3 times.
Next: [ADR 0007](decisions/0007-phase-2-living-world.md) splits Phase 2 into M2a, M2b, M2c; M2a
(items, inventories, ownership, households, food supply, the ADR 0006 rules) was approved
by the technical lead on 2026-12-07 for implementation on feat/m2a. M2b and M2c are not authorized.
Soak criteria for the M2a gate were confirmed with ADR 0007. Still open: RAM/disk margin (P0 in
PHASE_0_DECISION) and cleanup
(remote branch `feat/m1c`, `gh` install, temp pytest folder, old test databases in `data/m1c`).

Previous M1c checkpoint:

M1c was the increment, authorized on 2026-12-07; see
[ADR 0004](decisions/0004-m1c-local-inference.md) and [M1c guide](milestones/M1C.md).
Implements the local Ollama provider (M1-5), reason-coded fallbacks, circuit breaker,
token budget, pause/resume/unload and the timed soak tooling (M1-6).
M1b.2 was merged as PR #3. Implementation is complete and the source tree follows ADR 0005
(domain, engine, adapters, cli, tools).
Soak, run by the technical lead on 2026-12-07 and stopped by Ctrl+C after about 13 minutes
(last sample at 786 s) instead of the planned two hours; the lead judged the run uneventful.
The two-hour soak was therefore NOT performed and is an open item. Measured in that run
(report in data/trials/m1c/soak/20261207-182607, outside Git): 874 decisions, 830 model calls, 0 failures,
0 breaker skips, 44 urgent needs decided by rules, 0 engine rejections; latency p50 441 ms,
p95 545 ms, max 710 ms; prompt tokens 695 -> 708 (first to last quarter, max 721);
Ollama process about 125 MB (model in VRAM), GPU memory peak 6784 of 8192 MiB, GPU temperature
peak 59 C; free system RAM minimum 769 MB. The free-RAM minimum is below the proposed 2 GB
criterion. Correction (2026-12-07): it did not come from other programs. Ollama's separate
`llama-server` runner, which the sampler missed, held a ~5 GB copy of the weights in RAM (mmap);
see ADR 0006 correction. Restart/resume was exercised in the earlier rehearsal
(second run resumed at stored tick 284), not as a dedicated soak step.
Behavior finding: 721 of 874 accepted actions were `move` (82%), with no invitation and no
utterance at all. Infrastructure behaved stably; conversational behavior with the real model
is not demonstrated and needs its own proposal. The soak criteria in M1C.md were the agent's
proposals and were not explicitly confirmed by the lead.
Checks run by the agent on 2026-12-07: `ruff check .`, `ruff format --check .` and
`git diff --check` pass; `pytest` 241 passed using mocks and a fake HTTP transport, with
`--basetemp` outside the default temp folder (its permissions fail on this machine).
The agent made a handful of one-shot local Ollama calls (about 11, fictional fixture data) to check
that the action schema is accepted and that urgent needs are answered by rules; no soak was run
by the agent. The user's 5-minute rehearsal found a schema flaw (91.8% fallback) and the missing
hybrid needs policy; both are fixed (ADR 0004 addendum). Observed with the real model: for
non-urgent states it prefers `eat` even at hunger 20; prompt wording alone did not change that.
Limitations: prompt wording is a first version; token budget is an estimate (3 characters per
token) next to Ollama's real counts; sampler is Windows/NVIDIA only; model output is not
deterministic, so replay uses recorded decisions. Push/PR/merge for M1c is not authorized.
Proposed soak criteria are in the guide and await the technical lead's confirmation.

Previous M1b.2 checkpoint:

M1b.2 was the increment, authorized on 2026-12-07; see
[ADR 0003](decisions/0003-m1b2-bounded-conversations.md) and [M1b.2 guide](milestones/M1B2.md).
Implements bounded two-participant mock conversations, attributed claims, private delivery,
cooldowns, restart and replay (conversation portion of M1-4, privacy M1-3, recovery M1-2).
M1a and M1b.1 are merged in PR #1 and #2. The M1a user demo is confirmed;
no separate executed M1b.1 user demo is confirmed. The M1b.2 user demo was run by the
technical lead on 2026-12-07 and matched the guide: invite, accept, six alternating claims,
closure with cooldown, and private observations.
Checks run by the agent on 2026-12-07: `ruff check .` and `ruff format --check .` pass,
`pytest` 150 passed (with `--basetemp` outside the default temp folder, whose permissions
failed on this machine), and `git diff --check` is clean.
Limitations: mocks only; fixed fictional sentences; no real inference, RAM measurement
or long-run stability (M1c). M1c and later scope, and push/PR/merge for M1b.2,
are not authorized.

Previous M1b.1 checkpoint:

M1b.1 was authorized on 2026-12-07 after the M1a PR was merged and pulled.
See [ADR 0002](decisions/0002-m1b1-memory-goals.md) and [M1b.1 guide](milestones/M1B1.md).
Adds witnessed private memories, bounded retrieval and short persistent mock-proposed goals
(M1-3 and the goal portion of M1-4). M1b.2 conversations and M1c inference remain unapproved.
Implementation on feat/m1b1 is verified: 93 tests, Ruff lint/format and diff checks pass.
The product-owner M1b.1 demo remains to be run; no real inference was performed.

Previous M1a checkpoint:

Current decision checkpoint: PHASE_0_DECISION.md and ADR 0001. The technical lead approved
the architecture and M1a on 2026-12-07, accepting the recorded evidence limits. M1a is implemented
on feat/m1a: deterministic mock, configurable inhabitants, private observations, atomic SQLite
checkpoints/events and terminal stop/resume. See M1A.md for rules, verification and demo commands.
The product owner confirmed the M1a demo works on 2026-12-07 and requested a push and PR to main.
M1b.1 is now approved as described above. Remaining cognition, M1c model integration/soak
and later phases require separate approval.

M1a covers M1-1, M1-2, the observation portion of M1-3, activity scheduling from M1-4,
and mock terminal control from M1-5. Memories, goals, conversations and real inference remain open.
Formal RAM and long-term stability measurements remain open for M1c; Task Manager observation
is practical confirmation only. P0-1 and P0-6 approval recording is complete.

Historical Phase 0 progress (superseded by the checkpoint above):

Status: Phase 0 starter benchmark implemented; no simulation application. Python/uv/Pydantic benchmark
scope authorized on 2026-12-07. Toolchain and Git setup completed; starter harness mock checks pass.
User-run starter comparisons completed; 8B selected all ten preferred actions with prompt v2.
Expanded model-only run completed: 96% legal, 78% preferred. Hybrid run: 100% legal,
90% preferred overall (16 rule choices, 34 model choices), sampled peak 57.94 C.
First goal/dialogue run completed: four allowed goals, a declined invitation, and a private-information
scene ending before the second speaker replied. Agent review: BEHAVIOR_REVIEW_01.md; product-owner
acceptance pending. Next evaluation targets refusal response and intentional disclosure with seeded
transcripts, rather than repeating the same under-exercised scenes.
P0-5 acceptance, RAM measurement and broader behavioral evaluation remain outstanding.
See RUN_BENCHMARK.md.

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
| M1-6 | 1 | Demo and soak | Acceptance below passes before any five-person or graphical work. Closed with deviations (ADR 0006). |
| M2a | 2 | Items, inventories, ownership, households, food supply, ADR 0006 rules | Implemented; rehearsal and shortened restart soak analyzed (M2A.md). Two-hour criterion not met; lead declines longer run. Closure pending. |
| M2b | 2 | Dutch, gifts, time, leisure, shared meals, history, creative works | Implemented; see M2B.md for tests and measured limitations. |
| M2c | 2 | Headless tiles, pass-through walking and recovery | Accepted with the no-collision amendment in ADR 0009; see M2C.md. |
| Later | 3+ | Five inhabitants, visual world, economy, advanced creation, private website | Re-plan one phase at a time; no implementation authorization implied. |

## First small implementation milestone: M1, two persistent inhabitants

Full M1 contract below remains a roadmap, not authorization beyond M1b.2. Use two explicitly fictional profiles initially; real names/traits require a product-owner choice. Two private rooms and one shared room, finite food, hunger/energy/leisure needs, short goals, six action types, and bounded co-located dialogue. Shared provider, separate memories. Terminal status/event view and explicit pause/resume. No web, wallets, crafting or graphics.

Acceptance:

1. A fixed-seed mock run completes 1,000 decision opportunities with no invariant failures. Same recorded decisions reproduce the same state and event order.
2. Both inhabitants pursue activities and exchange a bounded conversation; a later observation retrieves an actual earlier witnessed event.
3. Restart preserves committed clock, needs, location, goal, private memories and in-progress activity. Fault injection before/after commits produces no duplicate resource consumption or missing corresponding events.
4. Permission and private-sentinel tests pass, including errors and retrieved memories. No nonexistent object, illegal room entry, or negative resource quantity can be committed.
5. Invalid JSON, illegal actions, provider timeout and unavailable Ollama produce bounded fallback and recovery without manual intervention or an unbounded queue.
6. A two-hour wall-time local-model soak completes without crashes; fallback <=5%, no unbounded conversations, measured inference budget honored. Report latency, memory, call count and repetition. This is an early gate, not evidence of 24-hour reliability.
7. Normal checks pass without a GPU, network, or Ollama. Real-model evaluations are explicitly selected.

Outcome: the technical lead closed M1 on 2026-12-07 with items 2, 3, 5, 6 and 7 only partly met
(ADR 0006). Items 2, 3 and 6 move to the Phase 2 acceptance in ADR 0007.

M1a implements the mock-provider tick/action/SQLite restart slice and isolated observations.
M1b.1 adds memory and goals. M1b.2 conversations are approved under ADR 0003;
M1c real inference still requires separate authorization.
