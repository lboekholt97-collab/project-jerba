# Project Jerba

Current checkpoint: [approved architecture and M1a](docs/PHASE_0_DECISION.md).

Current increment: [M3a local visual observer — run the demo](docs/M3A.md).
The browser follows the independently running Python simulation through a read-only local API.

Earlier increment: [M2b language, leisure, meals and creative works](docs/M2B.md), approved in
[ADR 0008](docs/decisions/0008-m2b-time-leisure-social.md), building on
[M2a items, ownership and households](docs/M2A.md). M1 (M1a, M1b.1, M1b.2 and
[M1c local inference](docs/M1C.md)) is merged and closed with recorded deviations
([ADR 0006](docs/decisions/0006-m1-closed-with-deviations.md)).

M1a demo and rules: [persistent mock terminal simulation](docs/M1A.md).

A local-first autonomous social simulation. M1a implements fictional inhabitants using a
deterministic mock, private observations, finite resources and atomic SQLite persistence.
Bounded private memories, short goals and conversations use the deterministic mock.
M1c adds an optional local Ollama provider. M2a adds items, containers, ownership, households,
food supply and travel times in a fictional town (`config/m2a.json`). M2b adds Dutch dialogue,
bounded conversation history, gifts, shared meals, simulation time of day, leisure, and drawings,
beats and paper crafts (`config/m2b.json`). Export finished works as SVG/WAV or a local gallery.
[M2c](docs/M2C.md) adds tile movement. The M3a viewer renders those tiles and their inhabitants.

Try the atelier (mock, no GPU; use a new database):

```powershell
$env:PYTHONPATH = "$PWD\src"
$env:UV_CACHE_DIR = "$PWD\.uv-cache"
uv run python -m jerba.cli --db data/m2b/demo.sqlite3 --config config/m2b_demo.json run --steps 24 --delay 0
uv run python -m jerba.cli --db data/m2b/demo.sqlite3 works
uv run python -m jerba.cli --db data/m2b/demo.sqlite3 export all --out data/m2b/demo
Start-Process data/m2b/demo/index.html
```

For real model output, use a different new database and add `--provider ollama` to `run`.
The demo places fictional inhabitants at home with materials and creative hobbies; it is a
focused demonstration, not evidence that they create equally often in a free-running town.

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
