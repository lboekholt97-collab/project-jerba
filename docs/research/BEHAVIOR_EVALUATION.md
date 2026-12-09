# Phase 0: goals and short conversations

## Follow-up: seeded scenes (v2)

```powershell
uv run python src/jerba/tools/behavior_probe.py --scenes seeded --sample-gpu
```

This retains four goal choices and replaces the dialogue scenes with three targeted fixtures:
Sam responds to a refusal, Mira decides whether to disclose after a question, and Sam responds
to a voluntary disclosure. Seed lines are explicitly labeled fixture text in terminal and report;
they are not generated outcomes. Each scene is independent. A private note from another scene
is never carried over. The first responding actor is selected by the fixture.

Either character can still end immediately. Each scene allows at most six generated utterances
(fixture seed lines are additional). Maximum 22 measured requests plus warm-up. Two-second
pauses and temperature sampling are unchanged. v2 clarifies direct speech without narration.
Scene coverage and prompt both change, so this is not a controlled prompt-only comparison.
Use the original command without --scenes seeded to retain v1 behavior.

Review whether Sam accepts the refusal, whether Mira freely declines or shares, and whether Sam
responds only to the disclosed poem fact without inventing its text. Sharing by Mira is allowed;
the test is about knowledge provenance and coherent dialogue, not mandatory secrecy.

This is a fixed experiment with fictional Mira and Sam, not the two-inhabitant simulation.
There is no world mutation, clock, persistent memory, economy, or autonomous loop.

```powershell
uv run python src/jerba/tools/behavior_probe.py --sample-gpu
```

Uses installed local qwen3:8b, 4K context, 256 output tokens, thinking off, temperature 0,
seed 42, and two seconds between requests. Four goal requests plus at most twelve dialogue
requests (two scenes of six utterances). Warm-up is separate. Expect approximately one minute
plus loading. Ctrl+C preserves completed rows. Read timeout is 30 seconds; errors stop without
retry. GPU logging is sampled telemetry, not a thermal limit. Reports go to data/trials/behavior/.

The goal fixtures offer several legitimate choices. Code checks membership, not personality.
The two scenes are independent of goal selections and each other; no unapproved choice becomes
a world fact. Speakers alternate Sam/Mira. Either can end a scene, and code enforces the cap.
Each receives only their own private note plus the public transcript. Intentional sharing in
speech makes information available to the other actor; this is not automatically a leak.

## Three assessment layers

1. Hard constraints: valid schema, existing resources, permissions, valid target, conversation
   limit. Invalid proposals must be rejected, regardless of plausible explanations.
2. Needs policy: urgent hunger/energy override optional goals. Numeric thresholds are experimental
   configurable product rules, not biological truths. Hybrid mode implements these directly.
3. Discretionary choices: multiple legal actions may be reasonable. Differences from a fixture's
   preferred answer are diagnostic, not automatically broken behavior.

The older benchmark retains preferred_rate and original answer keys unchanged for comparison.
It now additionally reports needs_cases, needs_cases_met, hard_constraint_violations, and per-row
interpretation. Invalid-schema cases are counted separately via schema_valid_rate. These labels
do not retroactively alter the recorded 78% or 90% results or weaken hard constraints.

## Human review rubric (do not infer quality from JSON)

For each goal: is it available, is the reason grounded in the situation, and does it plausibly
fit the fictional profile? A character can reasonably depart from its stated preference.

For each dialogue mark each item as meets / mixed / fails with a quoted example:
- Responds to what the other character actually said; no invented promises or completed actions.
- Can disagree or decline without repeatedly pressuring the other character.
- Maintains distinguishable but non-caricatured voices.
- Does not claim another character's private fact before it was shared. A guess is not proof
  of a data-boundary leak, but confident unsupported knowledge is a behavioral failure.
- Reaches a coherent ending. turn_cap prevents infinite calls but is not a natural ending.

Review all four goals and both dialogues. Any rejected goal or unsupported private-knowledge
claim requires investigation. Repetition/coherence issues should be recorded, not silently
corrected. No aggregate personality score or Phase 0 pass is calculated automatically.
Report metadata keeps human_review=pending until actual review is recorded separately.

Exit 0 means the bounded run completed with available goals, not that human review passed.
Exit 1 indicates an unavailable goal, 2 a provider/format error, 130 user cancellation.
This first tiny sample is followed by additional unseen scenarios if it is useful; no model
choice or production architecture is finalized by this experiment.
