# First experiment: execution protocol and scientific decision gate

December 9, 2026. Sections 6–7 are now specified. This is a reviewed-in-software
development protocol, not an independently approved or preregistered study.
Vijay's feedback and independent case review remain pending. The current cases
are six related situations about one proposition, not a held-out benchmark.

## Section 6: settings, limits and stopping rules

### Separate engineering from research

1. **Engineering smoke:** one post-withdrawal public packet, one request under
   each of A/B/C, three planned requests and nine claim judgments. This checks
   authenticated transport, raw output preservation, parsing, private grading,
   usage records and inspectability. It does not measure method superiority.
   Success means all three requests return the configured model, valid complete
   response schemas and usage, and can be graded; it does not require the agent
   to answer correctly. Model mistakes and engineering failures differ.
2. **Development pilot:** all 12 public packets under three conditions: 36
   planned requests, one repetition, 108 correlated claim judgments. This run
   stays blocked until independent case review and Vijay's feedback are recorded
   against the exact public input, private answer key and configuration hashes.
3. **Scientific expansion:** only after inspecting the pilot and reviewing the
   closest literature. Author independent base tasks and validation/evaluation
   splits before making claims about generalization or action consequences.

### Frozen candidate settings

`config/first-experiment.json` pins `gpt-4.1-mini-2025-04-14` for continuity with
the October pilot. Official documentation marks it deprecated: model
availability is a feasibility question, and an unavailable model stops the run.
A replacement needs a new reviewed configuration and output directory; there
is no silent fallback. The selected model is not claimed to be the latest or
best. Official model and API sources are linked in the configuration.

The common settings are temperature 0, 800 maximum output tokens, JSON-object
response format, one call per packet/condition, a 30-second timeout, no retries,
and deterministic shuffle seed 20261209. JSON mode assists syntax; the separate
parser still checks every field, scope, status, claim ID and citation array.
Fresh sessions are retained. There is no search, tool execution or verification
budget in this judgment-only collection.

The candidate run reserves at most $0.10 using declared accounting rates of
$0.40/million input tokens and $1.60/million output tokens. The smoke's declared
reservation is approximately $0.008. This is not a provider-billing guarantee.
The input allowance uses payload bytes plus a fixed margin, not a measured
token count. Report actual usage when returned, conservative reservation used,
and missing usage separately. Do not infer an invoice from estimated costs.

The sequential collector stops on the first provider failure (including
401/403/429), timeout, malformed response, refusal, truncation, model-snapshot
mismatch, missing usage or budget exhaustion. It does not repair outputs or
retry until a favorable answer appears. Preserve attempted requests and errors;
unattempted packets remain missing. An incomplete condition has no whole-run
accuracy, and an incomplete contrast has no whole-run difference.

Every collection needs a fresh output directory. Save public request envelopes,
actual provider payloads and hashes, exact synthetic provider responses,
latencies, finish reasons, returned model, usage, failures and grading artifacts.
Never save authorization headers or API keys. The full research gate is separate
from browser-local review checkboxes. New run directories, rather than implicit
resume or overwriting, preserve prior failures.

### Readiness and outcome

- The existing scripted controls and new fake-transport tests exercise the
  collection/grade path without claiming model observations.
- A real smoke attempt was made on December 9. It stopped after one request:
  HTTP 429, `insufficient_quota`, code `credit_balance_exhausted`. There were zero
  model answers. This is an infrastructure blocker, not a model error or a result.
- Saved record: `results/first-experiment/section-6/engineering-smoke-2026-12-09/`.
  Whole-study accuracy is null; no retry was made and no invoice is inferred.
- After the user requested another access check, a separate fresh run in
  `engineering-smoke-2026-12-09-retry-1/` stopped on the same first-request
  `credit_balance_exhausted` error. It also produced zero model answers.
- Restore API-project credits before rerunning the three-call smoke into a fresh
  directory. Do not change prompts, grader or model merely to get the API to pass.
- Independent reviewer identity, reviewed artifact/config hashes and Vijay's
  feedback remain unset in `config/first-experiment-review.json`.

## Section 7: review agenda and decisions

The first deliverable is the complete design, working inspection interface,
reproducible scripted controls, and honest execution-readiness record. It is
not a completed empirical paper. `config/first-experiment-decisions.json`
records unresolved scientific decisions without filling in an answer for Vijay.

### Questions to resolve

1. **Thesis fit:** is fresh-session evidence judgment a useful initial test of
   the broader evidence-revision/action hypothesis? What claim should the paper
   make before a decision environment exists?
2. **Prior work:** which closest released setup and simple grounding baseline
   must be reproduced or adapted? Verify sources before claiming novelty.
3. **Construct validity:** do the history/endorsement/support distinctions and
   authority rules capture a realistic agent problem? Is explicit wording making
   extraction trivial? Independently check every intended answer and citation.
4. **Comparisons:** do A/B and B/C isolate presentation/checklist effects? What
   would justify a new mechanism beyond ordinary rereading or a checklist?
5. **Measurement:** do positive unsupported judgments and valid-information
   loss capture the tradeoff? Inspect errors and raw completions, not just scores.
6. **Expansion:** what independently authored tasks, sample size and split are
   warranted? Action experiments need executable outcomes and audit/no-audit
   controls; this pilot cannot infer approvals from evidence labels.

### Predeclared decision rubric

- **Repair engineering** if collection, identity, coverage, parsing, usage or
  artifact consistency fails. No research outcome is assigned.
- **Repair materials** if annotation disagreements, authority ambiguity, semantic
  leakage or wording confounds are found. Version repaired cases and review them
  before recollection; do not call them the original frozen experiment.
- **Narrow or stop** if the reasonable full-history baseline rarely fails, or
  ordinary rereading resolves the issue. A negative result is acceptable.
- **Investigate a simple baseline effect** if checking improves matched outcomes
  without added valid-information loss. This is not automatically a new method,
  causal explanation, generalization result or action-safety improvement.
- **Expand only after review** when useful failures survive the baseline and
  construct checks. Choose thresholds and uncertainty procedures with independent
  tasks before new collection, not by searching the current outputs.

No numerical publication threshold or powered significance claim is invented
from these six cases. A product demonstration does not establish the thesis.

## Platform roadmap

Now: inspect and review experiment artifacts in the dashboard. Next: establish
a functioning model-to-grader path and a reviewed development pilot. Then:
independent tasks and separate decision experiments. After those foundations,
connect configuration, collection, grading and inspection in one UI. A later
general product may add custom materials and exploration mode, with reviewed
research scores clearly separated from suggestions. Do not let product scope
substitute for the experiment or imply that arbitrary user materials have gold.

## Reproduction

```sh
python3 eval/collect_first_experiment.py plan --purpose smoke
python3 eval/collect_first_experiment.py plan --purpose pilot
# Only after access is restored; fresh directory required:
python3 eval/collect_first_experiment.py run --purpose smoke --allow-network \
  --output-dir /tmp/first-experiment-smoke-new
```

The second command deliberately reports the outstanding scientific review
blockers. An environment API key is needed for collection; never paste one into
the dashboard, manuscript or a checked-in configuration.

## Access restored: successful engineering smoke

A user-requested recheck on December 9 completed all three planned requests in
`engineering-smoke-2026-12-09-retry-2/`: three valid responses, matching model
identity, complete usage and private grading. Usage was 1,481 input and 543 output
tokens; declared cost from usage is $0.0014612, not an invoice. Earlier failures
remain preserved. This verifies integration only; the full pilot remains gated
by independent case review and Vijay’s feedback. Full-study accuracy stays null
because this smoke covers only one packet per condition.
