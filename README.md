# Project Jerba

Current checkpoint: [approved architecture and M1a](docs/milestones/PHASE_0_DECISION.md).

Current increment: [ADR 0012 spots, outdoors and dialogue](docs/decisions/0012-spots-outdoors-dialogue.md),
after the [M3a local visual observer](docs/milestones/M3A.md).
The browser follows the independently running Python simulation through a read-only local API.

Earlier increment: [M2b language, leisure, meals and creative works](docs/milestones/M2B.md), approved in
[ADR 0008](docs/decisions/0008-m2b-time-leisure-social.md), building on
[M2a items, ownership and households](docs/milestones/M2A.md). M1 (M1a, M1b.1, M1b.2 and
[M1c local inference](docs/milestones/M1C.md)) is merged and closed with recorded deviations
([ADR 0006](docs/decisions/0006-m1-closed-with-deviations.md)).

M1a demo and rules: [persistent mock terminal simulation](docs/milestones/M1A.md).

A local-first autonomous social simulation. M1a implements fictional inhabitants using a
deterministic mock, private observations, finite resources and atomic SQLite persistence.
Bounded private memories, short goals and conversations use the deterministic mock.
M1c adds an optional local Ollama provider. M2a adds items, containers, ownership, households,
food supply and travel times in a fictional town (`tests/fixtures/m2a.json`). M2b adds Dutch dialogue,
bounded conversation history, gifts, shared meals, simulation time of day, leisure, and drawings,
beats and paper crafts (`tests/fixtures/m2b.json`). Export finished works as SVG/WAV or a local gallery.
[M2c](docs/milestones/M2C.md) adds tile movement. The M3a viewer renders those tiles and their inhabitants.

## Quick start

```powershell
.\jerba start             # world config/worlds/buurt.json with the mock; opens the viewer
.\jerba start -Ollama     # same world with the local model
.\jerba start -World jerba  # the real world in config/private/jerba.json (never in Git)
.\jerba assets            # turn pictures in each inbox/ into sprites
.\jerba stop
```

In the viewer, scroll to zoom, drag to pan, and use **Passend** to fit the map again.
See [the viewer guide](docs/milestones/M3A.md) for all options and
[ASSETS.md](docs/milestones/ASSETS.md) for pictures of inhabitants and furniture.

## Folder layout

| Folder | Contents | In Git |
|---|---|---|
| `config/worlds/` | Runnable fictional worlds | yes |
| `config/private/` | The real world, real people's images, and `inhabitants/<id>/` private pictures | never |
| `assets/shared/` | Shared pictures (furniture, fictional inhabitants); its `inbox/` is not tracked | yes |
| `tests/fixtures/` | Historical worlds kept for replay tests | yes |
| `docs/` | `HANDOFF.md`, `BACKLOG.md`, `decisions/` (ADRs), `milestones/`, `research/`, `original/` | yes |
| `data/runs/<world>-<mock\|ollama>/` | Database and logs per world and provider | no |
| `data/trials/` | Measurements and experiments worth keeping | no |
| `data/tmp/` | Test output; safe to delete with `.\jerba clean` | no |

## Earlier demos

Try the atelier (mock, no GPU; use a new database):

```powershell
$env:PYTHONPATH = "$PWD\src"
$env:UV_CACHE_DIR = "$PWD\.uv-cache"
uv run python -m jerba.cli --db data/runs/m2b-demo/world.sqlite3 --config tests/fixtures/m2b_demo.json run --steps 24 --delay 0
uv run python -m jerba.cli --db data/runs/m2b-demo/world.sqlite3 works
uv run python -m jerba.cli --db data/runs/m2b-demo/world.sqlite3 export all --out data/runs/m2b-demo/works
Start-Process data/runs/m2b-demo/works/index.html
```

For real model output, use a different new database and add `--provider ollama` to `run`.
The demo places fictional inhabitants at home with materials and creative hobbies; it is a
focused demonstration, not evidence that they create equally often in a free-running town.

- [Original project plan](PROJECT_PLAN.md)
- [Phase 0 assessment and proposed architecture](docs/milestones/PHASE_0.md)
- [Prioritized backlog and milestone acceptance](docs/BACKLOG.md)
- [Architecture approval and scope](docs/decisions/0001-phase-0-proposal.md)
- [Development instructions](AGENTS.md)
- [Source layout](docs/decisions/0005-layered-source-layout.md): domain, engine, adapters, cli, tools

PROJECT_PLAN.md is a byte-for-byte copy of the supplied docs/original/project-jerba.txt; the original is preserved. Later scoped decisions supplement the vision rather than silently rewriting it.

The Phase 0 starter benchmark is ready. With Ollama running:

```powershell
uv run python src/jerba/tools/benchmark.py
```

See [the run guide](docs/research/RUN_BENCHMARK.md) for what happens, how to read results, and how to run tests.
The Phase 0 experiments remain separate from the simulation engine and reproducible with their
existing commands. See [goals and conversations](docs/research/BEHAVIOR_EVALUATION.md) for those experiments.

Run M1a without Ollama or a GPU from the repository root. The source package is not installed;
set its path before invoking the module:

```powershell
$env:PYTHONPATH = "$PWD\src"
$env:UV_CACHE_DIR = "$PWD\.uv-cache"
uv run python -m jerba.cli --config tests/fixtures/m1a.json --db data/runs/m1a/world.sqlite3 run --steps 40
uv run python -m jerba.cli --db data/runs/m1a/world.sqlite3 status
```
