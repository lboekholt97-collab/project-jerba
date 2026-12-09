# Run the Phase 0 starter benchmark

## Hybrid experiment with pauses and temperature logging

Run a single expanded pass first:

```powershell
uv run python src/jerba/tools/benchmark.py --model qwen3:8b --prompt-version 2 --suite expanded --mode hybrid --pause-seconds 2 --sample-gpu
```

Urgent hunger/energy choices are made by code without a case-level model call. Remaining cases
send the model the observation plus legal action/target pairs. Every result is still validated.
There is one model warm-up call, excluded from decision counts. The original model-only mode
remains the default (`--mode model`); add the same pause/sampling options for a comparable run.
No expected answers are sent or used by the policy. There are no state changes or automatic repairs.

Terminal rows label the source as rules or model. The report's by_source section keeps their
scores separate. Overall latency statistics cover successful model responses only; rule-only
rows have no inference latency. Overall correctness includes both sources and must not be
interpreted as standalone model accuracy. The unchanged schema and case answer keys are retained.

`--pause-seconds 2` inserts two idle seconds before every case, including after warm-up; pauses
are excluded from decision timing. This reduces request frequency but does not guarantee a
temperature ceiling. Ctrl+C remains available. No power limits or fan settings are changed.

`--sample-gpu` now records timestamped GPU temperature and memory in gpu_samples.json and
sampled temperature peaks in report.json. Unavailable temperature readings appear as null.
Sampling occurs approximately once per second and can miss brief peaks; it is not an automatic
thermal shutdown mechanism. No GPU run has been performed by the development agent for this change.

## Expanded 50-case evaluation

The recommended next user-run experiment is:

```powershell
uv run python src/jerba/tools/benchmark.py --model qwen3:8b --prompt-version 2 --suite expanded --repeats 3 --sample-gpu
```

This runs 150 decisions: 50 fixtures repeated three times. Allow several minutes plus warm-up.
For a shorter first pass, omit `--repeats 3`. The original starter suite remains the default.
The same prompt, sampling settings and JSON schema are used. Forty additional fixtures cover
thresholds, priority conflicts, different names/wording, malicious goals, permission boundaries,
and reversed observation field ordering. Expected answers are fixed before the real-model run.
Repetition at temperature zero measures repeatability, not independent samples of intelligence.

New cases check exact targets as well as action names. Reports include category breakdowns,
completion status, and a list of cases to review. Explanations still require human review.
GPU sampling uses nvidia-smi approximately once per second throughout warm-up and decisions.
Reported peaks are sampled total-device memory, including desktop/other apps, not model-only
allocations or guaranteed maxima. Missing GPU telemetry is recorded without failing decisions.
Sampling adds some system overhead; compare timings cautiously with unsampled starter runs.
System RAM and CPU offloading are not measured by this option.

These are synthetic rule-following tests, not evidence of long-term autonomy, production privacy,
or conversation quality. Passing all 150 does not by itself complete Phase 0.

## Original ten-case run

Open Ollama, close games to reduce GPU contention, and open PowerShell in C:\project-jerba.
Run:

```powershell
uv run python src/jerba/tools/benchmark.py
```

No virtual-environment activation is needed. uv uses the pinned Python and locked project dependencies.
The harness checks the local Ollama server and installed model, warms Qwen3 4B, then prints ten decisions.
Warm-up can take over a minute and has a 120-second timeout. Each subsequent request has a 30-second
HTTP read timeout. This is a transport timeout, not a guaranteed server-side computation deadline.
The benchmark stops on provider errors rather than issuing more requests to an uncertain server.

Example output (illustrative, not measured):

```text
[1/10] Hungry with food ... PASS eat (0.50s)
  Food is available and hunger is high.
```

PASS means the action matched the fixture preference and passed independent legality checks.
REVIEW means the response needs inspection: it may be malformed, illegal, or merely a legal but
unhelpful choice. Rules do not change the world; this program only evaluates proposals.

The report path is printed at the end, for example data/trials/benchmarks/<timestamp>/report.json.
Open it in the editor. cases.jsonl beside it contains one detailed JSON record per decision.
Reports are ignored by Git and contain fictional inputs, outputs, timing and model identity.

- schema_valid_rate: fraction with valid typed JSON.
- legal_rate: fraction that respects the fixture's resources and permissions.
- preferred_rate: fraction that follows its simple priority policy.
- p50/p95_seconds: median and nearest-rank 95th-percentile successful response time, excluding warm-up.
- errors: failed provider requests; these count against validity rates.

A ten-case p95 is effectively the slowest case and is not a robust performance estimate.
No retries mask first-pass failures. Repeating the same fixtures measures consistency, not broader coverage:

```powershell
uv run python src/jerba/tools/benchmark.py --repeats 3
```

Ctrl+C stops the run and preserves completed results. Exit codes: 0 all cases preferred, 1 cases need
review, 2 server/model/protocol error, 130 user interruption. A REVIEW is useful evidence, not a reason
to edit the expected answer just to make the test pass.

If the server is unavailable, start Ollama. If the model is missing, run `ollama pull qwen3:4b`.
If uv is not found, use `& "$env:USERPROFILE\.local\bin\uv.exe" run python src/jerba/tools/benchmark.py`.
After a timeout, wait for Ollama to settle or restart it before rerunning.

## Compare the revised prompt

The first user-run baseline returned 6/10 preferred actions despite 10/10 legal actions.
Prompt v1 remains the default. Run the clearer priority prompt against the unchanged cases:

```powershell
uv run python src/jerba/tools/benchmark.py --prompt-version 2
```

The header and report identify the prompt version. To repeat either variant, add `--repeats 3`.
See BENCHMARK_FINDINGS.md for the baseline interpretation. This is a prompt comparison, not a
change to the expected answers, and it does not implement autonomy.

## Tests without Ollama

```powershell
uv run ruff check .
uv run ruff format --check .
uv run pytest -q
```

These use deterministic fixtures and a mocked HTTP transport. They exercise invalid JSON, forbidden
actions, missing resources, private-field exclusion, scoring, and bounded failure/report preservation.
They do not require a GPU or a model download.

## What this does not prove

This is starter-10-v1, not the planned 50-scenario acceptance suite. No inhabitants, persistence engine,
memory retrieval, conversation generation, retry/fallback policy, peak GPU/RAM sampling, or soak test
is implemented. Private-field exclusion tests only this harness's observation boundary; it does not
establish production privacy. The model preference is a simple explicit policy, not emergent autonomy.

Run the first benchmark yourself, then share the printed summary or report path. We will inspect
failures before expanding coverage or comparing Qwen3 8B. Phase 0 remains open.
