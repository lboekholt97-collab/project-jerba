# ADR 0001: Phase 0 architecture proposal

Status: Accepted for architecture and M1a only, 2026-12-07.

The technical lead explicitly confirmed approval in the new-chat handover: local modular Python
3.14.10, uv/uv.lock, Pydantic boundaries, pytest/Ruff, one SQLite writer using sqlite3 and
versioned SQL migrations; no ORM/API/frontend. Engine-authoritative rules and private observations,
one shared provider with separate contexts, no offline catch-up, fictional Mira/Sam fixtures.
Qwen3 8B Q4_K_M via Ollama is the provisional development model; M1a uses only a deterministic mock.
Statements remain claims, never automatic world facts; inhabitants have no host/internet tools.

Only M1a from ../PHASE_0_DECISION.md is authorized for implementation. M1b cognition, M1c model
integration/soak and later phases are not approved. No push, publication or paid services authorized.
Delivery follow-up, 2026-12-07: the technical lead confirmed the M1a demo works and explicitly
authorized pushing the feature branch and opening a PR to main in the existing private repository.
This supersedes the earlier no-push restriction for this delivery only; no merge or later scope
was authorized.
The lead reported no unusual Task Manager behavior; this is practical confirmation, not a formal
RAM measurement. Formal RAM and long-term stability validation remain open for later integration.
This approval accepts the documented evidence limits; it does not claim complete model validation.

The proposal and narrower earlier authorizations below are preserved as historical context.

2026-12-07 follow-up: technical lead authorized failure analysis, an optional benchmark experiment
combining deterministic urgent needs with model selection from legal choices, and temperature
logging/request pauses. This is limited to Phase 0; production cognitive policy remains proposed.

Historical proposal status: Proposed before the approval above. Date: 2026-12-07.

Context: The supplied vision is much larger than the first terminal validation. The machine is shared with gaming and has an observed 8 GB GPU. See ../PHASE_0.md for evidence and alternatives.

Decisions requested:

1. Adopt the terminal-first modular Python monolith and the M1 scope in ../BACKLOG.md; bring clock and privacy boundaries forward from Phase 2.
2. Use Python 3.14 + uv + Pydantic, SQLite via sqlite3 and versioned SQL, pytest/Ruff. Defer ORM, API and frontend dependencies.
3. Use sequential shared Ollama inference with independent contexts, bounded retry/fallback, and the proposed benchmark gates. Model winner remains undecided until measured.
4. Freeze logical time while waiting for the current decision and when the process is stopped; no offline catch-up for M1.
5. Use two fictional fixtures initially, or specify which two supplied inhabitants and what permitted profile details should replace them.

Consequences: Small dependency footprint and reproducible rules; initial simulation speed depends on sequential inference. Direct SQL needs disciplined migrations. Short contexts constrain memory and dialogue; measured retrieval quality will guide later work.

Rejected for now: microservices, full event sourcing, vector database, general agent framework, engineering-grade physics and cloud runtime inference. Reconsider only with a documented requirement.

Deferred decisions: Phaser versus PixiJS; detailed creation capability ontology; economy sources/sinks; authentication/tunnel provider; remote hosting; profile consent and website visibility. No dependency or service commitments are made here.

Operational authorization separate from architecture: local tool installation/model downloads and Git initialization remain pending the initial plan review. No purchase, push, remote repository creation or deployment is included.

Approval record: on 2026-12-07 the technical lead authorized the Phase 0 benchmark using Python/uv/Pydantic
and requested to run it personally. This approves the benchmark toolchain and fictional test harness only,
not the simulation milestone or all decisions above. Git and Ollama setup were separately authorized and
completed. Split broader accepted decisions into focused ADRs as implementation begins.
