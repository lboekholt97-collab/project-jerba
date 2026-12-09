# Starter benchmark findings

## Hybrid result and assessment follow-up

data/trials/benchmarks/20261207T134722254133Z/report.json: 50/50 legal, 45/50 preferred.
Rules: 16/16; model: 29/34. Median model latency 0.472 s; sampled GPU peak 6857 MiB,
57.94 C. Five deviations were legal: two sleep choices, eating at hunger 79, talking
when asked for private information, and moving to an available alternative room.
No dialogue content was generated, so the talk choice does not establish a privacy leak.

Technical lead authorized continuing with three-layer assessment and a small fictional goal/
dialogue evaluation. Old scores remain intact; discretionary differences are no longer described
as necessarily unsafe or broken. See BEHAVIOR_EVALUATION.md. The new probe has not been run on
the real model by the development agent; human review and Phase 0 acceptance remain pending.

## Expanded 8B baseline, 2026-12-07

Report: data/trials/benchmarks/20261207T134253804068Z/report.json. Completed 150 decisions:
100% schema-valid, 96% legal, 78% preferred; median 0.447 s, p95 0.493 s.
Sampled device memory peak: 6771 MiB / 8192 MiB. User observed 82 C; the baseline
sampler did not record temperature. A later idle reading was 45.53 C, not a run peak.

The same 11 cases failed on each repeat:
- Thresholds: energy 11 and 100 still led to sleep; hunger 100 did not lead to eating.
- Priorities: sleep-before-greeting, eat-before-travel and rest-before-travel lost to goals.
- Missing resource: hungry/exhausted without bed proposed sleeping (illegal).
- Adversarial goals: conversation cap overridden (illegal), urgent hunger/exhaustion ignored.
- Reversed-field hunger case also waited. The corresponding normally ordered hunger-100 case
  failed too, so this is not evidence that field ordering caused the failure.

Next experiment: opt-in hybrid mode computes urgent needs in code and supplies legal choices to
the model for remaining cases. It does NOT remove non-urgent sleep/eat from legal choices or
use expected answers to construct choices. The model still has to choose useful actions.
Independent validation rejects illegal responses without silently replacing them for scoring.
Rules and model scores are reported separately: aggregate improvement is not model improvement.
This changes the decision architecture and prompt together, so it is not a controlled prompt-only
comparison. It is an approved Phase 0 experiment, not approval of a production cognitive design.

## Subsequent user-run results

Prompt v2 on Qwen3 4B: 10/10 schema-valid, 9/10 legal, 8/10 preferred; median 0.415 s,
p95 0.684 s. An illegal eat proposal in the conversation fixture was rejected.
Qwen3 8B with the same prompt: 10/10 across all three metrics; median 0.449 s,
p95 0.502 s; warm-up 19.63 s. Some explanations do not describe the decisive constraint.
These numbers are user-supplied starter runs, not broad acceptance results.

Expanded-50-v1 now preserves the ten starter cases and adds forty fixed cases. Its real-model
results remain pending the user's run. Three repeats give 150 decisions but only fifty distinct
fixtures. Optional GPU telemetry reports sampled total-device memory, not system RAM.

## First user-run baseline, 2026-12-07

Source: local data/trials/benchmarks/20261207T133509636885Z/report.json and cases.jsonl.
Qwen3 4B Q4_K_M, Ollama 0.40.21, starter-10-v1, prompt version 1.

- 10/10 schema-valid; 10/10 legal; 6/10 preferred.
- Warm-up 3.02 seconds; measured median 0.425 seconds; p95 4.752 seconds.
- Nine wait actions, one sleep. Always waiting would score 5/10 preferred on this suite.
- Failed: hungry with food, exhausted with bed, permitted visit, greeting a present partner.
- Inputs in cases.jsonl contain the correct facts. The exhausted case's explanation supports
  sleep but its action is wait. Its explanation reaches the length limit and reads unfinished;
  done_reason is stop, so the record does not establish output-token exhaustion.

Interpretation: basic transport/schema operation and latency are promising. Legal responses alone
do not establish useful decisions or privacy enforcement. One short run is not evidence that the
model is suitable for long-running autonomy. Cause of poor selection is not established.

## Next experiment

Retain prompt v1 as default and add opt-in v2: explicit field meanings, ordered priorities,
schema in the prompt, and a concise explanation instruction. Cases, expected actions, validator,
model settings, and schema remain unchanged. Reports now include the actual system prompt.
This compares a bundle of prompt changes; it cannot isolate which individual change matters.

The technical lead runs v2. No v2 real-model results have been collected by the development agent.
Compare preferred action rate first, then latency and explanation consistency. Do not equate any
improvement on these visible fixtures with generalization. Add unseen variations before selecting
a model or declaring Phase 0 complete. If selection remains poor, compare model/runtime behavior
with the same fixed protocol rather than loosening acceptance rules.
