# Project Jerba development instructions

## Scope and authority
- Read PROJECT_PLAN.md and docs/milestones/PHASE_0.md before changing the project.
- M1 (M1a, M1b.1, M1b.2, M1c) is merged and closed with deviations (ADR 0006). M2a and all six M2b steps are implemented; approval and evidence limits are in ADR 0007 and ADR 0008. The lead authorized that delivery of all open branches to main on 2026-12-07. The lead accepted headless M2c on 2026-12-08 with pass-through inhabitants (ADR 0009, rules m2c-2); actor collisions remain only for historical m2c-1 replay. Later phases and any new push or merge require separate authorization. Next steps are in docs/HANDOFF.md.
- The technical lead owns product scope and major architecture decisions. Record proposals and approvals in docs/decisions; never describe a proposal as accepted.
- Work in small, reviewable increments. Do not introduce paid services, publish private data, or perform destructive operations without authorization.
- Use one implementation agent by default. Parallel agents require explicit authorization and separate ownership.

## Architecture invariants
- Only the deterministic simulation engine changes world state. Models propose allowlisted actions; validate shape, permissions, resources, and preconditions independently.
- Keep world rules independent of terminal, HTTP, renderer, database, and model SDKs.
- Runtime inhabitants have no shell, arbitrary file, credential, internet, or executable-code tools.
- Build each observation from that inhabitant's permissions and witnessed events. Never give the model the global state and ask it to forget private fields.
- Keep inhabitants configurable; never hardcode population size or real people's missing traits. Mark invented defaults as fictional.
- Use one shared model with separate request contexts. Bound context, output, retries, calls, and conversation turns.
- Persist time, scheduled activity, state changes, and corresponding events atomically. Use stable action IDs to prevent duplicate effects.
- Deterministic replay means identical initial state, rules/configuration, random state, and recorded external decisions. A model seed alone does not ensure replay.

## Approved coding conventions
- Python src/jerba package; typed public interfaces; small modules named for responsibilities.
- Layers (ADR 0005): domain (pure) <- engine <- adapters <- cli; tools is standalone. Dependencies point inward only; tests/test_architecture.py enforces it, so classify any new package there.
- Use Pydantic at input boundaries; simple Python domain types for rules. No orchestration framework without demonstrated need.
- Use integer simulation ticks and integer resource quantities; money uses integer minor units when introduced.
- UTF-8 files, LF line endings, snake_case Python names. Explain non-obvious invariants rather than narrating code.
- Lock dependencies with uv.lock; record interpreter and model versions/digests. Do not add a dependency for functionality adequately covered by the standard library.
- Configuration fixtures use fictional data. Keep real profiles, databases, logs, model transcripts, credentials, and backups out of Git.

## Verification and delivery
- Test deterministic rules, permission isolation, invalid model output, bounded failures, and interrupted persistence with mocks. Real-model evaluations are separate and optional for routine tests.
- Once configured, required checks: uv run ruff check ., uv run ruff format --check ., uv run pytest.
- Do not claim these commands or tests pass before the toolchain and tests exist.
- For each change, report behavior, checks actually run, limitations, and related backlog item. Update documentation when behavior changes.
- Use short feat/, fix/, or docs/ branches and focused commits after Git setup. Never push, merge, or rewrite history without authorization.
