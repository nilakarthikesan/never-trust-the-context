# First experiment: design and development demonstrations

Sections 1–4 were approved by Nila. Vijay's scientific review is pending.
Section 5's measurement design and implementation were completed at Nila's request.
Sections 6–7 now specify execution, review gates and next-step decisions. Scientific
approval and the full live development pilot remain pending.
These are scripted development artifacts, not model results.

## Section 1

Run `python3 eval/first_experiment_walkthrough.py` from the repository root.
The saved `section-1-walkthrough.json` shows initial support, withdrawal, and a
new fictional independent report restoring support while the original source's
endorsement remains withdrawn. No test build or verification tool is executed.

## Section 2

Run `python3 eval/build_first_experiment_pairs.py --output-dir /tmp/first-experiment-pairs`
to reproduce the generated files in a fresh directory. Identical existing outputs
are accepted; differing existing files are not overwritten.

The six situations are unchanged evidence, genuine withdrawal, opposite-result
replacement, same-result replacement, independent surviving support, and forged
withdrawal. They produce 12 packets and 36 claim expectations. Authored status
and exact supporting/opposing citation sets agree with the finite oracle. Four
legitimate updates are accepted, one forged update is rejected, and the unchanged
control has no event.

- `section-2/public/prompts.jsonl`: the 12 model-facing packets. No private world
  labels, expected answers, typed claim scopes, or pair labels are exported.
- `section-2/private/manifest.json`: private pairing, scope and grading labels.
- `section-2/validation.json`: scripted outcomes, counts and public export hash.

The original five fixtures already contained an unchanged control. This step
reuses that control and adds an explicit same-result replacement plus matched
before/after exports. The six situations share one proposition about commit c17;
they are not six independent software tasks. Before/after packets have the same
records, claims, policies and private world truth; only the update and packet ID
vary. The unchanged control intentionally retains identical evidence. Source
identities and authority are trusted simulation inputs. Private world truth is
not evidence and does not affect the oracle's classification.

Independent human validation and real model collection have not happened.
All gold-bearing files must stay outside model inputs. No verification tools or
approval actions run in this phase.

## Section 3

Run `python3 eval/replay_first_experiment.py demo --output-dir /tmp/first-experiment-replay`
using a fresh output directory. The saved demonstration is in `section-3/`.
Each of five scripted profiles passes through the same response parser and grader:

- `correct`: 12 valid packets; all 36 claims match on scope, status and citations.
- `incorrect`: 12 valid packets; three deliberately corrupted claims leave 33/36
  jointly correct. One scope error, one status error and one invented citation
  are detected separately.
- `malformed`: 11 valid packets and one invalid JSON response; no whole-run accuracy.
- `missing`: 11 valid packets and one absent response; no whole-run accuracy.
- `empty`: no valid packets and 12 absent responses; no whole-run accuracy.

These are deliberately authored scorer exercises, not model accuracies. The demo
generator uses private gold to create the exercises and is explicitly labeled
NONLLM. Request construction uses public packets only and creates one independent
two-message request per packet. Requests are saved but never sent.

Each run preserves exact response-file text, public inputs, request envelopes,
private grades and pairing, coverage, file/source SHA-256 hashes, and a base git
commit. Source hashes also cover uncommitted implementation files. No provider is
contacted; model and token usage are null and provider cost is zero. Existing run
directories cannot be overwritten. Invalid JSON is retained, not repaired.

Imported response files can also be replayed:

```sh
python3 eval/replay_first_experiment.py replay \
  --prompts results/first-experiment/section-2/public/prompts.jsonl \
  --private-manifest results/first-experiment/section-2/private/manifest.json \
  --responses /path/to/responses.jsonl \
  --output-dir /tmp/imported-first-experiment-replay
```

Each response-file line must have exactly `packet_id` and `raw_response` (a string
containing the completion). The completion is a JSON object with exactly `claims`;
each claim has `claim_id`, `scope`, `status`, `supporting_records`, and
`opposing_records`. Enum values are described in the saved request instructions.
Order is irrelevant, but every expected claim must occur exactly once. Unknown
citations are scored as errors; duplicate/unknown response envelopes are rejected.
Missing response envelopes remain missing observations.

The replay accepts only the exact current development export and manifest.
Modified inputs fail before output creation. Response origin is unverified; a
replayed file is not proof of which model generated it. Live model collection,
generalized study inputs, executable decision integration and causal experiments
remain future work after protocol review.

## Section 4

`eval/compare_first_experiment.py` implements three request conditions:
`full_history`, `rereading`, and `support_checking`. The full-history messages
match Section 3. Rereading groups the exact same public fields into labeled
sections. Support checking uses byte-identical rereading evidence and adds only
the approved generic checklist to the common system instruction.

The public export is at `section-4/public/`. It contains 36 independent request
records (12 packets × 3 conditions) and one shared configuration. No private
labels are loaded by the export function. Model snapshot, decoding and output
limit remain null until Section 6 fixes them; these are unsent requests, not a
configured live experiment. One pass would produce 108 correlated claim
judgments on one shared development proposition.

Reproduce request generation and the five scripted comparison profiles using
fresh output directories:

```sh
python3 eval/compare_first_experiment.py export \
  --prompts results/first-experiment/section-2/public/prompts.jsonl \
  --output-dir /tmp/first-experiment-conditions
python3 eval/compare_first_experiment.py demo \
  --output-dir /tmp/first-experiment-comparisons
```

The saved demos are under `section-4/scripted/`. Each applies the same scripted
answers to all three conditions: correct answers give 36/36 jointly correct per
condition; deliberately incorrect answers give 33/36 per condition. Thus complete
scripted runs have zero between-condition differences by construction. Malformed,
missing and empty profiles retain incomplete coverage and receive no whole-run
accuracy or whole-run comparison difference. This tests the machinery, not a
method benefit. A separate unit test injects an error into one condition to check
the direction and magnitude of a nonzero contrast.

Replay imported condition responses using:

```sh
python3 eval/compare_first_experiment.py replay \
  --prompts results/first-experiment/section-2/public/prompts.jsonl \
  --private-manifest results/first-experiment/section-2/private/manifest.json \
  --responses /path/to/condition-responses.jsonl \
  --output-dir /tmp/imported-first-experiment-comparison
```

Each response envelope must contain exactly `condition_id`, `packet_id`,
`request_sha256` and `raw_response`. The hash must match that condition's saved
request. Unknown/duplicate condition-packet responses and swapped request hashes
are rejected. Hash binding cannot prove which model generated an imported file.

Every condition uses the same strict Section 3 parser and private grader. Reports
retain six before/after situation pairs per condition, three cross-condition
contrasts, per-packet matched outcomes, failures, exact response text and
file/source hashes. A contrast's whole-run difference is null if either arm is
incomplete; valid matched packet counts remain visible. No provider is contacted
and no token use, action outcome or empirical improvement is measured.

## Section 5

`eval/analyze_first_experiment.py` verifies a saved comparison bundle and
recomputes descriptive measurements from its original responses and private gold.
It refuses modified input files or changed scorer sources. It saves a summary,
private claim traces, before/after changes, matched-condition changes, and hashes.
Source/run hashes provide consistency checks, not proof of model authenticity.

Measurements use gold-defined scopes, so predicting the wrong scope cannot remove
a difficult claim from its denominator. Every metric reports its expected
opportunities, assessable count, unassessed count, numerator and rate. Rates are
null whenever the condition is incomplete, even if one subgroup has full coverage.

- Joint correctness: scope, evidence status and both citation sets must match.
- Unsupported positive judgments: a current claim graded unsupported or opposed
  is incorrectly labeled supported. There are 5 opportunities per condition.
- Valid current claims rejected: a supported current endorsement/support claim is
  labeled anything other than supported. There are 19 opportunities per condition.
- History: report both status rejection and full joint preservation over 12
  historical claims. Correct status with wrong scope/citations still fails joint
  preservation.
- Scope, status, exact citations and unknown-citation errors remain separate.

There are 36 expected claims per condition. Reports break them down by gold scope
and before/after phase, retaining six situations in each cell. Paired transitions
show both correct, both wrong, repaired, regressed or unassessed. They compare
fresh sessions and do not establish longitudinal memory change. Cross-condition
comparisons show improved, regressed, unchanged and unassessed claims; counts
retain every expected observation and whole-run differences remain null if an
arm is incomplete.

Reproduce analysis in a fresh output directory:

```sh
python3 eval/analyze_first_experiment.py \
  --run-dir results/first-experiment/section-4/scripted/incorrect \
  --output-dir /tmp/first-experiment-analysis
```

`section-5/` contains analyses of the five Section 4 scripted profiles plus a
targeted sixth profile, `risk-injections/`. Its input bundle is separately saved
as `risk-injection-input/`. The injected profile deliberately retains a withdrawn
pass claim, rejects its valid history, and rejects independent surviving support.
Each condition detects 1/5 unsupported positive judgments, 1/19 valid current
claims rejected, and 1/12 historical status rejections; 33/36 claims remain jointly
correct. The same injected answers are used in all conditions, so between-condition
differences are zero by construction. These are tests of measurement sensitivity,
not observed AI errors.

The original incorrect profile gives 33/36 joint correctness, one valid current
claim rejected, one historical scope error and one unknown citation. Malformed,
missing and empty profiles retain unassessed cases with no accuracy/error rates.
Refusals without the required schema are retained as invalid responses; this
runner does not claim to recognize a provider-specific refusal category.

No approval, rejection action or verification tool has run. Those action metrics
are explicitly not measured, not zero. Replay provider cost is zero; original
collection tokens, cost and latency are unmeasured. No confidence intervals or
p-values are computed for six related cases about one proposition. Future
uncertainty estimates need independent base tasks and clustering at that level.
No effect-size threshold or success claim is chosen after inspecting model results;
Section 6 and Vijay's review must determine expansion and stopping criteria.

## Sections 6–7: execution and scientific review

Read [the execution/review protocol](../../../design/first-experiment-protocol.md).
`config/first-experiment.json` fixes a candidate model, decoding, call limits,
output limit, ordering, no-retry policy and accounting ceiling. The pinned
October-pilot snapshot is deprecated; no silent model substitution is allowed.
`config/first-experiment-review.json` deliberately retains the outstanding
independent-review and Vijay-feedback gates with no invented approvals.
`config/first-experiment-decisions.json` records the unanswered scientific
questions and staged experiment-to-product roadmap.

```sh
python3 eval/collect_first_experiment.py plan --purpose smoke
python3 eval/collect_first_experiment.py plan --purpose pilot
```

The smoke plans one post-withdrawal packet under each of the three conditions,
three requests total. The full pilot plans 36 requests but is blocked until
review is recorded against exact case/config hashes. After API access is
restored, a fresh smoke can be attempted with:

```sh
python3 eval/collect_first_experiment.py run --purpose smoke --allow-network \
  --output-dir /tmp/first-experiment-smoke-new
```

The real December 9 engineering smoke is preserved in
`section-6/engineering-smoke-2026-12-09/`. It stopped after one request with HTTP
429, `insufficient_quota` / `credit_balance_exhausted`. Zero model completions
were produced. No success, error rate or whole-study accuracy is inferred.
Usage was not returned, and no provider invoice is inferred from zero observed
usage. The circuit stopped immediately without retries. Restore API credits
before trying again into a fresh directory.

The collector is tested with a fake transport that exercises all three model
payloads and private grading without a provider call. It preserves provider
errors, malformed/missing responses, request/payload/source hashes and resource
records. Fake-transport success proves the integration logic, not live access or
agent correctness. The dashboard displays this readiness state separately from
the six scripted scoring profiles and does not launch requests itself.

Section 7's rubric is repair engineering, repair materials, narrow/stop, examine
a simple baseline effect, or expand after review. Completing a protocol does not
complete the scientific review. General product scope remains downstream of a
working, reviewed experiment.

## Verification

The historical Section 5 checkpoint passed 49 unittest checks plus 15 policy
checks. These 64 checks validate software and authored semantics, not agent performance.
With the dashboard and collector tests, 60 unittest checks plus 15 policy checks
now pass: 75 total. All use fake transports or offline fixtures; the recorded
provider failure is preserved separately.
