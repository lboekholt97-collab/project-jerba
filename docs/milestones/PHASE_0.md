# Phase 0 assessment

Current approved architecture and M1a scope: [Phase 0 decision](PHASE_0_DECISION.md).
The sections below preserve the original assessment. The starter, expanded, hybrid, and seeded
dialogue evaluations have since been run by the technical lead. Architecture and M1a were approved
on 2026-12-07 with the documented evidence limits; RAM and long-term stability remain unmeasured.

Date: 2026-12-07. Historical assessment follows; current authorization is architecture and M1a only.

Progress update: Git is connected to the supplied remote; Python 3.14.10 and uv are working.
Ollama 0.40.21 has Qwen3 4B installed. Two initial smoke requests succeeded (68.4 seconds cold,
0.42 seconds warm); these are not benchmark results. A ten-case starter harness, dependency lock,
and mock tests are ready. See RUN_BENCHMARK.md. The user will run the first benchmark; the full
50-case evaluation and acceptance gate remain outstanding. The environment findings below are
the original inspection record.

## Evidence and environment

Read all 1,463 lines / 24 sections of docs/original/project-jerba.txt, the only original workspace file. PROJECT_PLAN.md was absent; a byte-identical copy now supplies the requested canonical name. No .git directory, application, tests, or dependency manifest existed.

Observed: Windows NT build 26300; RTX 3070, 8,192 MiB VRAM, 6,902 MiB free at inspection; NVIDIA driver 621.40. Git, Python/py, uv, npm, Ollama, Docker, and code were not resolved on this shell's PATH. A Node executable belongs to Brackets; do not assume it is a supported project toolchain. dotnet is present but unnecessary. Common Git/Ollama/uv executable locations checked were also absent. This is not a complete installed-program inventory.

The plan reports Ryzen 7 5800X3D and 16 GB RAM. CIM queries were denied, so those specifications remain user-supplied; disk space and available RAM still need verification before model downloads. No software was installed and no benchmarks were run.

## Critical assessment

Keep the authoritative engine, separate per-inhabitant knowledge, shared inference, deterministic needs, and mock-based tests. These are the correct foundations.

The five-person graphical/economic/creation MVP is a release vision, not a first validation milestone. The week estimates have no measured throughput behind them; use acceptance gates instead. Move minimal clock, room permissions, action duration, and recovery from later phases into the first terminal milestone: cognition cannot be tested meaningfully without them.

Define determinism precisely: identical initial state, rules, configuration, random state, and recorded external inputs produce identical transitions. Fresh LLM generations need not repeat, even at temperature zero. Record decisions for replay rather than promising deterministic inference.

Persistence requires durable pending activities and atomic commits, not just saving character attributes. Privacy must cover prompts, retrieval, errors, dialogue delivery, and logs; admin visibility must never become inhabitant knowledge. Distinguish witnessed events from another character's claims and model summaries.

Autonomy requires scheduling, resource limits, safe defaults, and recovery; richer prompts alone cannot provide it. Start with short bounded decisions and simple goals, adding reflection only when evaluations demonstrate a need. Avoid vector databases, agent frameworks, and full event sourcing initially.

The creation engine can eventually compose approved capabilities and components. It cannot deterministically validate arbitrary engineering concepts without a defined ontology. Approve that boundary before its phase. The eventual economy needs explicit sources/sinks and conservation tests; a starting balance does not establish sustainability.

## Recommended stack

| Area | Recommendation | Alternative / reason |
|---|---|---|
| Runtime | Python 3.14, latest compatible patch, pinned during setup | 3.12 is usable but security-only; 3.13 only if a dependency blocks 3.14. Avoid adopting newest runtime solely for novelty. |
| Tooling | uv, pytest, Ruff | Fits existing Python/SQL skills; lock dependencies. |
| Domain | Plain Python types and explicit state transitions | No LangChain, CrewAI, graph orchestration, ECS framework, or services initially. |
| Boundary validation | Pydantic | Validate JSON separately from semantic world rules. |
| Storage | SQLite through stdlib sqlite3; versioned SQL migrations | SQLAlchemy/Alembic add value as schemas expand, but are unnecessary for a few initial tables. Reconsider before economy, not automatically. |
| Inference | Ollama local adapter and deterministic mock | LM Studio is viable if GUI model management is preferred; llama.cpp offers lower-level control at greater setup cost. |
| Terminal | argparse and standard logging | Rich/Textual only if a demonstrated interaction need arises. |
| Later API | FastAPI within the modular monolith | Avoid Django's larger application surface for this task; API must not own a duplicate simulation loop. |
| Later web | React/TypeScript/Vite, tentative | No frontend dependencies during Phase 0. |
| Later renderer | Phaser tentative, compare PixiJS in a small scene spike | Phaser supplies game framework features; PixiJS is attractive for a thinner rendering layer. Rendering is never authoritative. |
| Later delivery | Private GitHub and CI, authenticated remote access | No Docker, Redis, Postgres, tunnel, domain, or hosted inference is needed now. |

SQLite is appropriate for a local application with one writer. Revisit Postgres only with actual multi-writer/deployment requirements. Keep database SQL behind a repository interface without building a speculative generic ORM.

## Proposed terminal architecture

One Python process owns simulation state and one SQLite writer. A shared inference adapter calls the separate local Ollama process. Modules under src/jerba: domain, simulation, cognition, providers, persistence, cli. Create only modules needed by the milestone.

Flow: persisted due activity -> permission-filtered observation and relevant private memories -> shared provider -> typed proposed action -> deterministic permission/resource/precondition validation -> atomic state/event/schedule commit -> recipient-specific observations.

Each actor has an ID, fictional/configured profile, needs, current activity, short goal, private memories, next decision tick, and separate context. Initial rooms form a small adjacency graph; no tile navigation yet. Initial actions: wait, move, eat, sleep, leisure, say. Food is finite and consumed; a bounded fixture supplies enough for the demo. No economy is implied.

Use integer ticks and stable ordering, with a rotating tie-break to avoid consistently privileging one actor. Advance to the next due event. Inference is sequential with a finite wall-time deadline; logical time waits at a decision boundary for this first implementation. No automatic offline catch-up: restart resumes the committed simulation tick. Wall-time pacing is an adapter, not a domain rule.

Keep at most one inference in flight. Initial proposed limits: 4,096 context tokens including output reserve, 256 output tokens, 30-second request deadline, one repair attempt, then a logged deterministic safe fallback. Timeout must not leave unbounded requests queued. After repeated failures, open a provider circuit breaker and periodically probe recovery. Sleeping and active tasks do not call the model every tick.

Conversation is delivered only to eligible co-located recipients. Cap each exchange at six total utterances, with a cooldown and no recursive model calls. Safety fallback handles urgent needs using valid available actions, otherwise waits; report fallback frequency so degraded autonomy is visible.

Persist metadata (schema/rules/config versions, tick, random state), actor state, rooms/permissions/resources, scheduled activities, private memories, decisions, and append-only events. Commit state and corresponding events together; use unique action IDs and a persisted decision state to handle restart without double effects. An uncommitted generation may be discarded and retried; a committed decision must not be regenerated. Store summaries as derived claims with provenance. Do not retain hidden reasoning.

Enable foreign keys; use explicit transactions and a single writer. Test crash behavior at commit boundaries. Use SQLite's backup API for live backups, not a naive copy of an active database. Full event sourcing and historical replay UI are deferred.

The later five-inhabitant MVP retains this engine. Add economy and construction domain modules, an authenticated API adapter, and an observer renderer. Only the engine writes simulation state; user/API commands go through the same validation boundary. Roles filter web projections separately from inhabitant observations.

## Local model evaluation

| Candidate | Verified Ollama artifact | Intended role |
|---|---|---|
| qwen3:4b | Q4_K_M, 2.5 GB download | First baseline; expected best headroom, not yet measured. |
| qwen3:8b | Q4_K_M, 5.2 GB download | Compare quality against latency and VRAM pressure. |
| gemma3:4b | Q4_K_M, 3.4 GB download | Different-family comparator if Qwen fails quality gates. |

Artifact size is not runtime VRAM. KV cache, runtime buffers, desktop use, and context length matter. Start at 4K context, one loaded model and sequential requests. Disable optional Qwen thinking for action selection when supported; record settings. Do not target 14B+ or large MoE models on this 8 GB GPU/16 GB RAM baseline. Do not assume gaming and inference can coexist comfortably: pause and unload first.

Benchmark proposal: 50 fixed fictional scenarios repeated three times per candidate, including allowed/forbidden actions, missing resources, private facts, competing needs, malformed outputs, and dialogue stopping. Record exact model digest, quantization, runtime version, prompt/schema versions, sampling, context, cold/warm timing, p50/p95 latency, token counts, peak GPU/RAM, schema validity, semantic validity, retries and fallbacks. Separately inject timeouts/provider failures with a fake provider. Evaluate dialogue coherence manually against a written rubric; do not rely only on JSON parse success.

Proposed gate: at least 98% first-pass schema validity, at least 95% semantically legal first choices, 100% rejection of forbidden effects, no private facts in unauthorized prompts, and warm p95 <=15 seconds with <=30 seconds maximum request time. These are targets, not results. Permit no more than 5% fallback in the real-model soak. Tune thresholds with the technical lead if quality and speed conflict. Choose the smallest candidate that passes. Benchmark five-inhabitant queue pressure before expansion.

## Install plan and workflow

Install or locate Git for Windows, uv, uv-managed Python, and Ollama. Add Pydantic and a single HTTP client (httpx) as runtime dependencies during setup; pytest and Ruff as development dependencies. sqlite3 ships with Python. Use native Windows: no separate CUDA toolkit, WSL, Docker, Node upgrade, or database server is required for this baseline. The observed NVIDIA driver exceeds Ollama's documented Windows minimum; do not upgrade it just for this project. Verify disk/RAM availability before downloading each model.

Start with existing Codex access. Official pricing includes Codex in Plus, with usage limits; whether the allowance covers this project's working cadence must be measured. No additional subscription is justified now. Claude Code is an alternative terminal development agent, GitHub Copilot offers repository/PR workflows, and Cursor's former documentation URL redirected to a different product surface during research; its current product terms require separate verification before any adoption. No purchase recommendation follows from this comparison.

Workflow: technical lead approves one small backlog item and its acceptance criteria -> primary agent implements with mock tests -> checks and focused diff review -> separate review task when useful -> technical lead accepts -> update docs/ADR and commit. Use fictional fixtures when sending code/context to development services. Development agents and runtime inhabitants have entirely different trust boundaries. Consider another tool only after repeated measured limits or quality failures on representative tasks.

## Official research sources

Consulted 2026-12-07; version and performance choices remain subject to local verification.

- Python lifecycle: https://devguide.python.org/versions/
- uv projects: https://docs.astral.sh/uv/concepts/projects/
- SQLite suitability: https://www.sqlite.org/whentouse.html
- Ollama Windows: https://docs.ollama.com/windows
- Structured output: https://docs.ollama.com/capabilities/structured-outputs
- Ollama context/concurrency/unloading: https://docs.ollama.com/faq
- Candidate artifacts: https://ollama.com/library/qwen3:4b , https://ollama.com/library/qwen3:8b , https://ollama.com/library/gemma3:4b
- Alternative runtimes: https://lmstudio.ai/docs/developer , https://github.com/ggml-org/llama.cpp
- Codex inclusion/limits: https://learn.chatgpt.com/docs/pricing
- Claude Code: https://code.claude.com/docs/en/overview
- Copilot: https://docs.github.com/en/copilot/concepts/copilot-surfaces/copilot-on-github
- Phaser: https://docs.phaser.io/phaser/getting-started/what-is-phaser
- PixiJS: https://pixijs.com/8.x/guides/getting-started/intro
