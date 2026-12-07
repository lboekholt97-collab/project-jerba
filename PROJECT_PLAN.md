# PROJECT JERBA
## Autonomous AI Social Life Simulation — Project Plan & Development Strategy

# 1. Project vision

Project Jerba is a persistent autonomous AI life simulation inspired by:

- Pino's World (https://pinos.world/)
- Habbo Hotel
- The Sims
- Generative AI agents
- Emergent social behaviour
- Economic sandbox simulations

The objective is to create a living virtual neighbourhood inhabited by autonomous AI characters based on my real-life friend group.

The inhabitants live independently, develop relationships, pursue personal interests, create objects, participate in an economy and interact with their real-world counterparts.

The world continues evolving when nobody is watching, provided the simulation server is running.

There is no predefined storyline, victory condition or mandatory objective.

**We create the laws of their universe, not the story of their lives.**

# 2. Initial population

The initial population consists of five autonomous inhabitants.

## Laurens

- Married to Nynke.
- Lives together with Nynke.
- Professional data engineer and consultant.
- Interested in technology, gaming, fitness and entrepreneurship.
- Analytical and interested in solving problems.
- Potential interest in automation and building efficient systems.

## Nynke

- Married to Laurens.
- Shares a house with Laurens.
- Has her own independent personality, interests, goals, memories and possessions.
- Detailed personality specification will be supplied later.

## Sadi

- ERP consultant.
- Has his own house.
- Detailed personality, interests, habits and behavioural characteristics will be supplied later.

## Guy

- Background in retail management.
- Has his own house.
- Detailed personality, interests, habits and behavioural characteristics will be supplied later.

## Rick — Ricky Ray Jerba

- Dutch.
- Loves sleeping and gaming.
- Values privacy, comfort and independence.
- Has a dry sense of humour.
- Selectively motivated.
- Owns a private house and a mysterious locked shed.

### Visual identity

Use the previously generated Ricky Ray Jerba character concept sheet as the initial visual reference.

- Close-cropped hair.
- Beard.
- Distinctive glasses.
- Dark open overshirt.
- Light T-shirt.
- Relaxed clothing.
- Calm, slightly tired expression.

The other character designs will be supplied later.

All character traits represent initial simulation conditions and must not permanently dictate behaviour.

Do not invent personal characteristics about real people where specifications are missing. Use configurable fictional defaults until more information is supplied.

Billy is no longer part of the initial population, but the architecture must support adding him or other inhabitants later.

# 3. World design

The graphical world should resemble a modern interpretation of classic Habbo Hotel.

## Initial locations

### Laurens and Nynke's house

A shared residential environment containing:

- Bedroom.
- Living room.
- Kitchen.
- Gaming and office area.
- Personal possessions.
- Shared furniture and household resources.

Both inhabitants have individual inventories and finances, with support for shared household assets and expenses.

### Sadi's house

Private residential space with configurable furniture and equipment.

### Guy's house

Private residential space with configurable furniture and equipment.

### Rick's house

A comfortable house containing:

- Gaming setup.
- Comfortable bed.
- Sofa.
- Kitchen.
- Entertainment equipment.

### Rick's secret shed

A restricted private location owned by Rick.

Nobody can enter without permission.

Other inhabitants must not automatically know what happens inside.

Rick independently determines what the shed is used for. He may store possessions, develop inventions, conduct experiments or invite other inhabitants inside.

The shed should initially be largely empty.

Privacy must be enforced by the simulation engine rather than relying on language model instructions.

### Shared playground

A public environment where inhabitants can:

- Meet.
- Socialise.
- Experiment.
- Build structures.
- Test inventions.
- Play games.
- Cooperate.
- Organise activities.

The playground should evolve based on their decisions.

### Marketplace

A commercial environment for selling products, purchasing inventions, negotiating prices and offering services.

### Supply shop

Provides food, tools, equipment, components and construction materials.

### Social hub

A café, pub or communal gathering location where spontaneous social interactions can occur.

### Undeveloped land

Reserved for future expansion.

Inhabitants may eventually acquire land and establish new buildings or businesses.

# 4. Core simulation principles

The simulation must follow these principles:

1. Autonomy: inhabitants make their own decisions.
2. Persistence: changes to the world survive restarts.
3. Privacy: inhabitants only know what they have legitimately observed or learned.
4. Realism: actions have material, economic and physical consequences.
5. Ownership: objects, buildings and resources have identifiable owners.
6. Emergence: relationships, goals and events develop naturally.
7. Extensibility: new inhabitants can be added through configuration.
8. Human interaction: real-world users can influence circumstances without directly controlling inhabitants.
9. Security: runtime agents cannot access the host computer or execute unrestricted code.
10. Observability: important decisions and world events are recorded.

# 5. Autonomous cognitive architecture

Every inhabitant must have independent:

- Identity and personality.
- Physical needs.
- Simulated emotional state.
- Interests and preferences.
- Short-term and long-term memory.
- Episodic and semantic memory.
- Beliefs and knowledge.
- Personal goals.
- Relationships.
- Skills.
- Inventory.
- Financial state.
- Private information.
- Daily routines.
- Ongoing projects.

## Cognitive cycle

Each inhabitant periodically performs the following cycle:

1. Observe the environment.
2. Retrieve relevant memories.
3. Evaluate physical needs.
4. Consider current interests and goals.
5. Select the next meaningful action.
6. Submit a structured action request.
7. Receive validation from the simulation engine.
8. Execute the action when approved.
9. Observe the actual outcome.
10. Update memories and internal state.
11. Reflect periodically.
12. Revise goals when appropriate.

The simulation engine must be authoritative.

Language models determine intentions, plans, dialogue and creativity. They do not directly manipulate world state.

## Physical needs

Potential needs include:

- Hunger.
- Energy.
- Entertainment.
- Comfort.
- Hygiene.
- Social interaction.
- Creativity.
- Curiosity.

Needs change through deterministic simulation rules.

Different inhabitants should prioritise these needs differently.

## Goal management

There is no global objective.

Inhabitants independently create personal goals, such as:

- Improve their house.
- Save money.
- Organise a party.
- Create a new product.
- Learn a skill.
- Develop a business.
- Improve a relationship.
- Investigate an unusual event.

Goals may be abandoned, revised or replaced.

## Reflection

Periodically, inhabitants should reflect on previous experiences, reconsider their beliefs and generate new ambitions.

Implement mechanisms to prevent:

- Repetitive behaviour.
- Endless conversations.
- Constant planning without execution.
- Memory loss.
- Excessive requests for human assistance.
- Uncontrolled personality drift.
- Omniscient knowledge of the world.

Simulated emotions and internal narratives are behavioural representations, not evidence of consciousness.

# 6. Relationships and social simulation

With five inhabitants, social interaction is a primary feature.

Relationships should include individual dimensions such as:

- Friendship.
- Trust.
- Respect.
- Annoyance.
- Gratitude.
- Familiarity.
- Rivalry.
- Dependence.

Relationships are directional. Laurens's opinion of Guy does not necessarily equal Guy's opinion of Laurens.

Inhabitants remember:

- Conversations.
- Promises.
- Gifts.
- Debts.
- Disagreements.
- Shared experiences.
- Collaborations.
- Invitations.
- Private information.

## Social activities

Support activities such as:

- Visiting friends.
- Hosting dinners.
- Barbecues.
- Gaming together.
- Parties.
- Working on shared projects.
- Negotiating agreements.
- Making plans.
- Helping each other.

## Group chat

Eventually implement a fictional messaging application where inhabitants can independently:

- Send private messages.
- Participate in group chats.
- Organise activities.
- Make announcements.
- Share information.
- Invite each other somewhere.

Conversations should have natural stopping conditions and must not trigger infinite chains of LLM calls.

## Households

Laurens and Nynke form the first household.

Support:

- Shared residence.
- Individual possessions.
- Shared assets.
- Household expenses.
- Joint purchases.
- Shared responsibilities.
- Independent personal activities.

Households must be configurable rather than hardcoded.

# 7. Realistic creation and construction engine

This is a defining feature of Project Jerba.

Inhabitants must be able to create new objects without relying entirely on predefined crafting recipes.

However, they cannot simply describe an invention and have it magically appear.

Every creation must respect the capabilities and limitations of the simulated world.

## Object properties

Objects may contain:

- Materials.
- Components.
- Dimensions.
- Weight.
- Colour.
- Structural properties.
- Functional capabilities.
- Manufacturing requirements.
- Required tools.
- Skill requirements.
- Production time.
- Production cost.
- Durability.
- Quality.
- Ownership.
- Market value.

## Creation process

1. An inhabitant develops an idea.
2. The inhabitant generates a structured blueprint.
3. The simulation validates the design.
4. Required materials and tools are identified.
5. The inhabitant acquires missing resources.
6. Construction begins.
7. Construction consumes simulated time and resources.
8. The engine determines the outcome and quality.
9. The object becomes physically visible in the world.
10. The inhabitant may use, modify, sell or dismantle it.

Invalid or incomplete designs must receive meaningful feedback.

## Technical approach

Investigate:

- Component-based object definitions.
- Parametric geometry.
- Structured JSON blueprints.
- Modular construction.
- Material constraints.
- Connection rules.
- Simplified physics.
- Capability-based object functionality.
- Procedural isometric rendering.

Creativity must be possible within defined engineering constraints.

A chair must be capable of being used as a chair. A lamp requires appropriate components and a supported power source.

## Manufacturing progression

Start with:

- Furniture.
- Decorations.
- Storage.
- Simple structures.
- Basic functional objects.

Expand later into:

- Mechanical objects.
- Electronics.
- Machines.
- Automation.
- Advanced manufacturing.

Do not attempt engineering-grade physical simulation.

Do not allow generated code to execute unrestricted on the host computer.

# 8. Economy and marketplace

Implement a believable fictional economy.

Proposed initial balance: 1,000 G per inhabitant, configurable during balancing.

## Core economic mechanics

- Individual wallets.
- Shared household assets.
- Transaction ledger.
- Buying materials.
- Purchasing equipment.
- Selling products.
- Marketplace listings.
- Negotiation.
- Production costs.
- Product quality.
- Inventory management.
- Living expenses.
- Equipment maintenance.
- Supply and demand.

## External customers

The economy must not rely exclusively on inhabitants buying products from each other.

Implement statistical external customers with varying:

- Budgets.
- Needs.
- Preferences.
- Price sensitivity.
- Quality expectations.

Products should not automatically sell.

Demand should depend on functionality, price, quality, availability, reputation and market conditions.

External customers should initially be deterministic or statistical simulations rather than expensive additional LLM agents.

## Future economy

Eventually support:

- Businesses.
- Employment.
- Commercial partnerships.
- Contracts.
- Loans.
- Investments.
- Property development.
- Rental income.
- Product licensing.
- Manufacturing automation.
- Customer reviews.
- Advertising.

Money must enable opportunities rather than become the mandatory objective.

Inhabitants may choose leisure over work.

# 9. Real-world user interaction

The website should support private accounts for the real-world friend group.

Each user can follow and interact with their own autonomous digital character.

## Regular user capabilities

- Observe the shared world.
- Follow their own character.
- View permitted memories and activities.
- Send messages.
- Offer gifts.
- Fulfil or decline requests.
- Purchase marketplace products using fictional currency.
- Suggest activities.
- Review their character's creations.
- Receive notifications.

Inhabitants retain autonomy and may decline offers or disagree with their real-world counterparts.

## Administrator capabilities

Laurens has additional administrator permissions:

- Observe all world locations.
- Inspect agent states.
- Inspect technical decision records.
- Give money and resources.
- Introduce new objects.
- Create world events.
- Offer paid commissions.
- Modify permissions.
- Expand locations.
- Pause the simulation.
- Change simulation speed.
- Save and restore snapshots.
- Perform emergency overrides.
- Configure model providers.
- Configure inference budgets.
- Add new inhabitants.

Administrative actions must be logged.

## Requests and wishlists

Inhabitants may independently request:

- Money.
- Equipment.
- Furniture.
- Materials.
- Tools.
- Funding.
- New locations.
- Assistance with projects.

The appropriate human user can approve, decline or negotiate.

Gift delivery options:

- Direct administrative delivery.
- Optional gift acceptance.
- Anonymous delivery.
- Objects placed in the world for discovery.

## Privacy and consent

Because the inhabitants are inspired by real people, keep the initial project private.

Obtain consent before using detailed personal characteristics or making representations publicly accessible.

Clearly distinguish fictional simulated behaviour from the real people represented.

Do not expose another user's private information through the website without appropriate permissions.

# 10. Website and visual design

The website should be a responsive web application accessible from desktop and mobile browsers.

## Visual style

- Habbo Hotel-inspired isometric pixel art.
- Tile-based rooms.
- Recognisable characters.
- Animated movement.
- Persistent furniture.
- Visible object interactions.
- Speech bubbles.
- Day/night lighting.
- Character portraits.
- Consistent original visual assets.

Avoid using copyrighted Habbo assets without permission. Create original assets inspired by the general isometric aesthetic.

## Main navigation

### World

Interactive visual representation of the neighbourhood.

Users can switch between rooms and follow inhabitants.

### Characters

Individual character profiles containing permitted:

- Current activity.
- Mood.
- Needs.
- Interests.
- Goals.
- Inventory.
- Skills.
- Relationships.
- Activity history.

### Marketplace

Browse products, prices, sellers and available stock.

### Inbox

Requests, messages, invitations and notifications.

### Timeline

Chronological history of world events.

### Projects

View ongoing inventions and construction projects where permitted.

### Analytics

Economic statistics and behavioural history.

### Admin

Restricted world administration interface.

## Future features

- Progressive Web App.
- Mobile push notifications.
- Daily world summaries.
- Historical world replay.
- Alternative simulation branches.
- Public spectator mode, subject to consent and security requirements.

# 11. Technical architecture

Use a local-first modular architecture.

The provisional technology stack is:

| Component | Proposed technology |
|---|---|
| Backend | Python 3.12 |
| Dependency management | uv |
| API | FastAPI |
| Data validation | Pydantic |
| Persistence | SQLite |
| ORM | SQLAlchemy |
| Database migrations | Alembic |
| Local inference | Ollama |
| Frontend | React + TypeScript + Vite |
| Game renderer | Phaser |
| Live communication | WebSockets |
| Backend tests | pytest |
| Frontend tests | Vitest + Playwright |
| Code quality | Ruff |
| Version control | Git |
| Repository | Private GitHub repository |
| CI/CD | GitHub Actions |
| Remote access | Cloudflare Tunnel + authenticated access |

These technology choices are provisional.

Evaluate alternatives before committing to major architectural decisions, particularly game rendering, model inference and cognitive architecture.

## Architectural components

### Simulation engine

Responsible for:

- World state.
- Time.
- Movement.
- Physical needs.
- Actions.
- Permissions.
- Inventory.
- Economic transactions.
- Object construction.

### Cognitive engine

Responsible for:

- Personality.
- Memory retrieval.
- Goal generation.
- Planning.
- Decision-making.
- Dialogue.
- Reflection.

### Model provider

Provides a common interface for:

- Ollama.
- Local models.
- Optional cloud APIs.
- Mock models for testing.

### Scheduler

Coordinates agent decisions and timed activities.

Avoid calling an LLM every simulation tick.

An inhabitant sleeping, walking, gaming or constructing something should generally not require continuous inference.

### Persistence

Stores current state, memories, transactions and event history.

### Frontend

Displays the authoritative simulation state and submits authorised user actions.

The graphical interface must not control the simulation's fundamental logic.

The simulation must continue without an active browser session.

## System architecture

    Real-world users
           |
    Private web application
           |
    Authentication and authorisation
           |
    FastAPI REST / WebSockets
           |
    Simulation engine
      |           |            |
    World       Economy      Crafting
      |           |            |
    Persistent state and event history
           |
    Cognitive engine and scheduler
           |
    Shared model provider
           |
    Local LLM / optional cloud LLM

Each inhabitant has separate context, memory, knowledge and identity.

All five inhabitants may share one loaded language model.

# 12. Hardware and model strategy

Available hardware:

- Windows gaming PC.
- AMD Ryzen 7 5800X3D.
- NVIDIA RTX 3070 with 8 GB VRAM.
- 16 GB system RAM.
- ChatGPT Plus subscription.

The computer is also used for gaming.

## Local inference strategy

Start by benchmarking quantised models in the 4B–8B parameter range.

Qwen3 4B and 8B are initial benchmark candidates, not permanently selected models.

Evaluate current alternatives based on:

- Inference speed.
- VRAM consumption.
- RAM consumption.
- Structured output reliability.
- Personality consistency.
- Creativity.
- Reasoning.
- Planning.
- Context requirements.
- Long-running behavioural quality.

Use sequential inference rather than loading five separate models into GPU memory.

## Performance requirements

- Configurable population size.
- Configurable decision frequency.
- Limited context windows.
- Relevant memory retrieval.
- Event-driven decisions.
- Scheduled reflection.
- Ability to pause simulation.
- Ability to unload the model.
- Graceful restart recovery.
- Optional hybrid inference.

Begin development with two inhabitants.

Scale to five after validating the architecture and model performance.

Do not purchase additional hardware before identifying an actual bottleneck.

# 13. AI-assisted development strategy

I am a professional data engineer with experience in:

- Python.
- SQL.
- Azure.
- Fabric.
- Databricks.
- dbt.
- CI/CD.
- Git.
- Data architecture.
- Automated testing.

I have less experience in frontend development, game development and autonomous cognitive architectures.

I want to act as the project's architect and technical lead while using AI coding agents extensively for implementation.

## Development tooling

Evaluate current capabilities of:

- OpenAI Codex.
- Claude Code.
- Cursor.
- GitHub Copilot.
- Other relevant agentic coding platforms.

Determine whether my existing ChatGPT Plus subscription is sufficient.

Do not recommend additional subscriptions unless they provide measurable value.

## Development-agent organisation

Start with one primary implementation agent and use separate review tasks when appropriate.

Potential specialised responsibilities:

- Architecture.
- Backend and simulation.
- Cognitive architecture.
- Frontend and game rendering.
- Economy and crafting.
- Testing.
- Security and code review.

These do not necessarily require separate permanently running AI agents.

Use parallel development agents only when tasks have clearly defined interfaces and limited overlap.

Use separate Git branches or worktrees where parallel implementation provides value.

All agents must follow the same architectural decisions and repository instructions.

# 14. Repository structure

Proposed monorepository:

    project-jerba/
    ├── backend/
    │   ├── agents/
    │   ├── cognition/
    │   ├── world/
    │   ├── actions/
    │   ├── economy/
    │   ├── crafting/
    │   ├── relationships/
    │   ├── memory/
    │   ├── persistence/
    │   ├── scheduler/
    │   └── api/
    ├── frontend/
    │   ├── src/
    │   │   ├── game/
    │   │   ├── scenes/
    │   │   ├── components/
    │   │   ├── pages/
    │   │   └── dashboard/
    │   └── public/
    │       └── assets/
    ├── config/
    │   ├── characters/
    │   │   ├── laurens.yaml
    │   │   ├── nynke.yaml
    │   │   ├── sadi.yaml
    │   │   ├── guy.yaml
    │   │   └── rick.yaml
    │   ├── households/
    │   ├── world.yaml
    │   ├── economy.yaml
    │   └── materials.yaml
    ├── tests/
    │   ├── unit/
    │   ├── integration/
    │   ├── simulation/
    │   └── evaluation/
    ├── docs/
    │   ├── PROJECT_PLAN.md
    │   ├── ARCHITECTURE.md
    │   ├── WORLD_RULES.md
    │   ├── COGNITIVE_ARCHITECTURE.md
    │   ├── CHARACTER_SPECIFICATIONS.md
    │   ├── ECONOMY_RULES.md
    │   ├── ART_DIRECTION.md
    │   ├── BACKLOG.md
    │   └── decisions/
    ├── AGENTS.md
    ├── README.md
    ├── pyproject.toml
    ├── uv.lock
    ├── .env.example
    └── .gitignore

Adjust this structure where a simpler approach is justified.

Do not introduce unnecessary microservices.

# 15. Persistence and analytics

Use a transactional persistence model combined with an append-only event history.

Potential entities include:

- Agents.
- Agent state.
- Households.
- Memories.
- Goals.
- Relationships.
- Skills.
- Rooms.
- Permissions.
- Objects.
- Inventories.
- Blueprints.
- Projects.
- Wallets.
- Transactions.
- Market listings.
- Conversations.
- Requests.
- Gifts.
- World events.
- Snapshots.
- Users.
- Inference metrics.

Design the data model to support historical analysis.

Track metrics such as:

- Daily activities.
- Hours spent sleeping.
- Hours spent gaming.
- Social interaction.
- Financial balances.
- Income and expenses.
- Marketplace sales.
- Inventions.
- Construction projects.
- Relationship changes.
- Goal completion.
- Model calls.
- Inference latency.
- Token consumption.
- Validation failures.
- Resource consumption.

The state of the simulation must survive unexpected shutdowns.

Historical replay may initially use snapshots and recorded events. Full event sourcing is not mandatory.

# 16. Security

Runtime agents must never be permitted to:

- Execute shell commands.
- Execute unrestricted generated code.
- Access arbitrary personal files.
- Access credentials.
- Spend real money.
- Directly manipulate database records.
- Modify their own wallets.
- Bypass world permissions.
- Read another inhabitant's private memories.
- Access unrestricted real-world internet resources.

Use allowlisted, validated simulation tools.

Implement:

- Structured output validation.
- Transaction integrity.
- Authentication.
- Role-based authorisation.
- Memory isolation.
- Prompt injection resistance.
- Resource limits.
- Inference budgets.
- Request rate limiting.
- Backups.
- Error recovery.
- Administrative audit logs.

Do not expose the Ollama inference endpoint, database or unrestricted administrative interfaces publicly.

# 17. Hosting strategy

## Phase 1 — Local development

Run everything on my Windows PC.

Access the website through localhost.

No hosting subscription or domain purchase required.

## Phase 2 — Private friend-group release

Host the backend, simulation, model and database on my PC.

Make the website accessible to authorised friends using a secure tunnel, such as Cloudflare Tunnel.

Use authenticated access and application-level user permissions.

Avoid exposing router ports directly to the internet.

A domain name is optional depending on the selected access solution.

The simulation is only available while the PC and relevant services are running.

## Phase 3 — Independent cloud hosting

If continuous availability becomes important, investigate migrating the application and database to a cloud server.

Inference may then use:

- A remote local model server.
- Cloud AI APIs.
- Dedicated inference infrastructure.

Only migrate when the benefits justify the additional costs.

# 18. Development roadmap

## Phase 0 — Research and initiation

Indicative duration: Week 1.

Tasks:

- Evaluate architecture choices.
- Benchmark suitable local models.
- Configure development tools.
- Initialise Git repository.
- Establish coding standards.
- Create project documentation.
- Create architecture decision records.
- Define MVP scope.
- Configure testing.

Acceptance criteria:

A local model can reliably return structured, validated decisions on the available hardware.

## Phase 1 — First autonomous inhabitants

Indicative duration: Weeks 1–2.

Tasks:

- Implement character configuration.
- Implement model provider abstraction.
- Implement two independent agents.
- Implement structured actions.
- Implement needs.
- Implement private memories.
- Implement the decision scheduler.
- Implement basic conversations.
- Implement persistent agent state.
- Implement mock models for testing.

Acceptance criteria:

Two inhabitants can independently make decisions, communicate, remember experiences and resume after a restart.

No graphical interface is required.

## Phase 2 — Living world

Indicative duration: Weeks 2–3.

Tasks:

- Implement world clock.
- Implement rooms.
- Implement tile-based movement.
- Implement inventories.
- Implement ownership.
- Implement room permissions.
- Implement household support.
- Implement sleeping, eating and leisure.
- Implement social activities.
- Implement world event history.

Acceptance criteria:

Inhabitants interact with a persistent world and cannot bypass physical, inventory or permission constraints.

## Phase 3 — Visual prototype

Indicative duration: Weeks 3–4.

Tasks:

- Implement isometric rendering.
- Implement placeholder character sprites.
- Create initial room layouts.
- Implement movement animations.
- Implement object rendering.
- Implement speech bubbles.
- Implement room switching.
- Connect the frontend to live simulation state.

Acceptance criteria:

The inhabitants visibly move through the world and interact with objects without requiring browser-driven simulation logic.

## Phase 4 — Population and social systems

Indicative duration: Weeks 4–5.

Tasks:

- Activate all five inhabitants.
- Benchmark five-agent inference.
- Implement directional relationships.
- Implement shared household mechanics.
- Implement invitations.
- Implement group activities.
- Improve dialogue scheduling.
- Validate memory isolation.

Acceptance criteria:

All five inhabitants can coexist, interact and independently develop relationships without unacceptable inference delays.

## Phase 5 — Economy

Indicative duration: Weeks 5–6.

Tasks:

- Implement wallets.
- Implement transaction ledger.
- Implement resource catalogue.
- Implement supply shop.
- Implement marketplace.
- Implement product listings.
- Implement statistical customer demand.
- Implement sales and inventory management.
- Implement basic living expenses.

Acceptance criteria:

Inhabitants can independently earn, spend, save and lose fictional money through validated transactions.

## Phase 6 — Creation engine

Indicative duration: Weeks 6–8.

Tasks:

- Implement materials.
- Implement component catalogue.
- Implement structured blueprints.
- Implement design validation.
- Implement construction requirements.
- Implement manufacturing duration.
- Implement resource consumption.
- Implement procedural object rendering.
- Implement quality and durability.
- Integrate products with the marketplace.

Acceptance criteria:

Inhabitants can independently design, manufacture, use and sell new objects within realistic simulation constraints.

## Phase 7 — Human interaction

Indicative duration: Weeks 8–9.

Tasks:

- Implement user accounts.
- Implement user permissions.
- Implement observer dashboard.
- Implement individual character pages.
- Implement gifts.
- Implement requests.
- Implement messaging.
- Implement administrative controls.
- Implement pause and resume.
- Implement snapshots.

Acceptance criteria:

Real-world users can interact with their digital counterparts without directly controlling their decisions.

## Phase 8 — Private release

Indicative duration: Weeks 9–12.

Tasks:

- Configure secure remote access.
- Improve mobile interface.
- Test authentication.
- Test permissions.
- Test restart recovery.
- Conduct extended simulations.
- Evaluate autonomous behaviour.
- Balance the economy.
- Optimise inference.
- Improve visual assets.
- Collect feedback from the friend group.

Acceptance criteria:

The simulation can run for at least 24 hours without requiring constant manual intervention, assuming sufficient hardware availability and inference capacity.

Authorised friends can safely access the website.

# 19. MVP scope

The initial MVP must contain:

- Five configurable autonomous inhabitants.
- Four households.
- Private houses.
- Rick's secret shed.
- Shared playground.
- Persistent state.
- Independent memories.
- Basic needs and activities.
- Personal goals.
- Conversations.
- Relationships.
- Habbo-inspired graphical interface.
- Basic economy.
- Supply shop.
- Marketplace.
- Simple realistic object construction.
- Gifts and requests.
- Administrator controls.
- Secure private website access.

Explicitly postpone:

- Advanced manufacturing.
- Complex electronics.
- Factories.
- Banking and loans.
- Extensive property development.
- Agent-generated executable games.
- Unrestricted external internet access.
- Large populations.
- Public multiplayer.
- Engineering-grade physics.
- Advanced mobile applications.
- Fully automated image generation for every object.

# 20. Testing strategy

Implement automated tests throughout development.

Critical scenarios:

- An inhabitant cannot enter an unauthorised room.
- Rick's private shed contents remain private.
- Private memories cannot leak between inhabitants.
- Purchases cannot exceed available funds.
- Transactions cannot duplicate money.
- Construction cannot consume unavailable materials.
- Invalid blueprints are rejected.
- Invalid model responses are handled safely.
- Conversations terminate naturally.
- Agents recover from failed actions.
- Gifts may be accepted or declined.
- Agent decisions survive restart recovery.
- Shared household finances remain consistent.
- Unauthorised website users cannot access private data.

Behavioural evaluations:

- Do the inhabitants develop distinct personalities?
- Do they remember important experiences?
- Do they create independent goals?
- Do they revise unsuccessful plans?
- Do relationships evolve coherently?
- Do they avoid excessive repetition?
- Can they create feasible objects?
- Can they function without continuous human intervention?
- Are they entertaining and surprising to observe?

Use deterministic mock model providers in automated tests.

Use real models in separate behavioural evaluation runs.

# 21. Budget

Initial development budget:

- Existing PC: already available.
- Existing ChatGPT Plus: already available.
- Local inference: no API fees.
- Open-source development tools: €0.
- Optional assets: €0–30.

Initial recurring expenses consist primarily of electricity.

Optional domain: approximately €10–20 annually, depending on registrar.

Example electricity assumptions:

- Average PC consumption: 100–200 W.
- Electricity rate: €0.25/kWh.

Estimated monthly electricity:

- 3 hours/day: €2.25–4.50.
- 8 hours/day: €6–12.
- 24 hours/day: €18–36.

Actual consumption must be measured.

Optional cloud inference and hosting costs must be calculated using current provider pricing and measured model usage.

Avoid purchasing additional subscriptions or hardware before benchmarking.

# 22. Risks

## Local model limitations

Small models may struggle with coherent long-term planning and creativity.

Mitigation: benchmark alternatives, constrain actions and introduce optional hybrid inference.

## Excessive development scope

The project could become a full-scale game development effort.

Mitigation: strict phase boundaries and working prototypes.

## Repetitive behaviour

Agents may repeatedly perform similar activities.

Mitigation: novelty mechanics, relevant memory retrieval, reflection and behavioural testing.

## Unrealistic creations

Agents may propose objects that cannot function.

Mitigation: deterministic blueprint validation and component-based capabilities.

## Economic imbalance

Money may accumulate indefinitely or disappear too quickly.

Mitigation: transaction monitoring and balanced economic sources and sinks.

## Privacy

Inhabitants may obtain information they should not know.

Mitigation: strict observation boundaries, access controls and isolated memories.

## Hardware contention

Local inference may interfere with gaming.

Mitigation: pause and unload functionality, sequential inference and resource limits.

## Security

Remote website access introduces security risks.

Mitigation: authenticated access, application-level permissions, restricted network exposure and audit logs.

# 23. Definition of success

Project Jerba succeeds when I can leave the simulation running and later discover that:

- The inhabitants independently pursued activities.
- Relationships changed through actual interactions.
- Personal goals emerged.
- Products were created.
- Economic transactions occurred.
- Social events were organised.
- Unexpected but coherent events happened.

The objective is not maximum feature count.

The objective is a believable, entertaining and persistent parallel world containing autonomous inhabitants inspired by my friend group.

# 24. Instructions for the AI development agent

Act as my principal AI architect and senior software development partner.

Before implementing the complete system:

1. Review this project plan critically.
2. Identify architectural risks and unnecessary complexity.
3. Evaluate the proposed technology stack against current alternatives.
4. Recommend an achievable technical architecture.
5. Evaluate appropriate local and cloud models.
6. Determine whether additional development tools or subscriptions are justified.
7. Create a prioritised implementation backlog.
8. Establish clear architectural boundaries.
9. Create AGENTS.md with coding instructions.
10. Create the required project documentation.
11. Propose the first small implementation milestone.
12. Initialise the repository when authorised.

Development rules:

- Do not implement the complete project in a single iteration.
- Work in small, testable milestones.
- Keep the system functional after each milestone.
- Prefer simple, maintainable solutions.
- Avoid unnecessary frameworks and infrastructure.
- Explain important architectural decisions.
- Record architectural decisions in ADRs.
- Write automated tests for deterministic world rules.
- Never grant runtime agents unrestricted system access.
- Never hardcode the architecture to exactly five inhabitants.
- Keep model providers replaceable.
- Keep the simulation independent of its graphical interface.
- Maintain documentation as the project evolves.
- Do not install paid services or commit to subscriptions without my approval.
- Ask for approval before major architectural changes or destructive operations.

For your first assignment, focus on Phase 0.

Review the project, inspect the available development environment where permitted, propose the architecture, identify necessary installations, define the development strategy and establish the initial backlog.

Do not start implementing unrelated future features.

The first technical milestone is a persistent terminal-based simulation with two independent autonomous inhabitants using a shared model provider and validated actions.

Once this milestone works reliably, continue through the remaining development phases.