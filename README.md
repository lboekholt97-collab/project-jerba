# Project Jerba

Current checkpoint: [approved architecture and M1a](docs/PHASE_0_DECISION.md).

Current increment: [M1c local inference and soak](docs/M1C.md) with a local Ollama model.
M1a, [M1b.1 memory and goals](docs/M1B1.md) and [M1b.2 conversations](docs/M1B2.md) are merged.

M1a demo and rules: [persistent mock terminal simulation](docs/M1A.md).

A local-first autonomous social simulation. M1a implements fictional inhabitants using a
deterministic mock, private observations, finite resources and atomic SQLite persistence.
Bounded private memories, short goals and conversations use the deterministic mock.
M1c adds an optional local Ollama provider; later phases remain outside this implementation.

- [Original project plan](PROJECT_PLAN.md)
- [Phase 0 assessment and proposed architecture](docs/PHASE_0.md)
- [Prioritized backlog and milestone acceptance](docs/BACKLOG.md)
- [Architecture approval and scope](docs/decisions/0001-phase-0-proposal.md)
- [Development instructions](AGENTS.md)
- [Source layout](docs/decisions/0005-layered-source-layout.md): domain, engine, adapters, cli, tools

PROJECT_PLAN.md is a byte-for-byte copy of the supplied project-jerba.txt; the original is preserved. Later scoped decisions supplement the vision rather than silently rewriting it.

The Phase 0 starter benchmark is ready. With Ollama running:

```powershell
uv run python src/jerba/tools/benchmark.py
```

See [the run guide](docs/RUN_BENCHMARK.md) for what happens, how to read results, and how to run tests.
The Phase 0 experiments remain separate from the simulation engine and reproducible with their
existing commands. See [goals and conversations](docs/BEHAVIOR_EVALUATION.md) for those experiments.

Run M1a without Ollama or a GPU from the repository root. The source package is not installed;
set its path before invoking the module:

```powershell
$env:PYTHONPATH = "$PWD\src"
$env:UV_CACHE_DIR = "$PWD\.uv-cache"
uv run python -m jerba.cli run --steps 40
uv run python -m jerba.cli status
```
