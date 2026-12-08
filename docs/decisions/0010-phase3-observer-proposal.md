# Phase 3 proposal: watch the simulation

Status: M3a implementation authorized on 2026-12-08. After reviewing the proposed
scope below, the lead instructed “Implement the local viewer” in this checkout.
Delivery acceptance, later increments, pushing and merging remain separate decisions.

## First increment: M3a local observer

Build a small browser viewer that makes the existing simulation understandable. Use the
fictional M2c population and rooms, simple original placeholder graphics and a readable
isometric grid. Show room switching, inhabitants moving, current activities, needs and
delivered speech. Allow selection of an inhabitant to follow and inspect its current state.
Keep the first delivery focused on observing the simulation before investing in detailed art.

The Python engine remains the only world-state writer and scheduler. A local administrator
read-only projection supplies committed positions, time, activities and permitted event data;
the browser observes and animates them. Opening a second tab must not add another simulation
loop or inference calls. Closing the browser must not stop or change the simulation.
Keep administrator projections separate from inhabitant model observations. No public hosting
or remote access is included in this increment.

Choose the API and frontend contracts in a small design/spike first. React/TypeScript/Vite and
Phaser or PixiJS are candidates from Phase 0, not approved dependencies or final decisions.
Validate the update/animation design against M2c's decision-boundary commits: one transaction
can contain several tile steps. The viewer must use recorded movement data or a deterministic
projection of it, rather than invent authoritative positions or drive the engine from frames.
Keep actor pass-through behavior from `m2c-2`; any sprite overlap handling is presentation only.

The local prototype uses one standard-library loopback HTTP server, short SQLite
read transactions and a Canvas 2D renderer with native browser controls. Polling a
sequence cursor fits the existing decision-boundary commits and lets each tab recover
independently. The observer derives the remaining waypoints of a committed walk with
the engine's grid routing function. A subsequent movement event confirms each animated
step. This increment leaves the longer-term production stack open.

## Acceptance for that increment

- The viewer renders the actual committed world and shows movement and speech across rooms.
- A selected actor's room, position, activity and needs agree with the administrator state.
- Two browser tabs do not duplicate time advancement, actions or model calls.
- Closing/reopening the viewer leaves the simulation and its persisted state intact.
- Disconnects/reconnects converge to the latest committed state without duplicated effects.
- Domain/engine remain independent of API, frontend and rendering libraries; existing replay,
  privacy and persistence checks continue to pass.

Five real profiles, relationship mechanics, economy, advanced creation, polished art and
deployment remain later decisions. Existing limitations in M2B.md still apply. No additional
long real-model soak is implied by this proposal.

## Suggested development model

Recommendation: GPT-6.2 Astra in Codex, with High reasoning for the initial API/frontend
integration and review. This is a workload recommendation, not a local benchmark. GPT-6.2 Sol
is a reasonable alternative for smaller, well-defined follow-up tasks. The inhabitants'
existing local model is a separate choice and does not change for this visual prototype.

Official guidance checked on 2026-12-08:

- [Code generation: frontend development](https://developers.openai.com/api/docs/guides/code-generation#frontend-development)
  recommends GPT-6.2 Astra or GPT-6.1 Sol for frontend work.
- [Work/Codex model guide](https://learn.chatgpt.com/docs/models) recommends Astra for demanding
  projects and Sol for everyday coding; High/Extra High suit difficult multi-step work.
