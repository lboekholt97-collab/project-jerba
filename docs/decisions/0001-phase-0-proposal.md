# ADR 0001: Phase 0 architecture proposal

Status: Proposed, awaiting technical lead approval. Date: 2026-12-07.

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

Approval record: none. Split accepted decisions into focused ADRs as implementation begins; record technical lead, date and amendments.
