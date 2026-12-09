# Task-and-evidence workbench: proposed modes

Status: product/research design proposal. Neither custom-material ingestion nor
live agent execution is implemented by the current dashboard. The existing UI
inspects authored development cases and saved scripted NONLLM results.

## Shared workflow

Both modes can eventually use task definition, evidence records with explicit
source identity, withdrawal/replacement events, agent requests, cited answers,
and inspection of traces. They should share response validation and the grading
rules wherever those rules have the necessary reference information. The mode
does not change the meaning of a metric; it changes what reference information
is available and how confidently an evaluation can be interpreted.

## Research mode

A case has explicit task/evidence rules and independently reviewed reference
answers. Users can choose validated cases, compatible task templates, and
predefined evidence updates. They can also author new cases, but those cases
remain development material until their labels are reviewed and frozen.
Arbitrary combinations are not automatically validated research cases.

For an evaluated run, the answer key stays outside model inputs. Configuration,
evidence, model requests/responses, coverage, and source identities are recorded.
The grader can compare expected scope, evidence status, citations, and (once an
action environment is integrated) decision eligibility with actual outputs.

Research mode is not merely a menu of inputs, and selecting an authored example
does not make it a held-out benchmark. The existing six situations around one
proposition remain unvalidated development material pending independent review.

## Exploration mode

Users provide their own task and materials, initially pasted text. They assign
source IDs and explicit authority/withdrawal metadata. Uploads, search, and live
model collection are later integrations, not current features.

Some checks can be exact given structured inputs: output validity, whether a
cited source ID exists, coverage, and whether an answer cites a source explicitly
marked withdrawn. Other questions need reviewed labels or human adjudication:
whether a passage entails the claim, whether a withdrawal was legitimate, whether
history was misrepresented, or whether the factual answer is true. A lexical or
citation match alone cannot establish semantic reliance or factual correctness.

Display deterministic checks, human-reviewed grades, and any future model-judge
suggestions separately. Do not present a model's suggested support judgment as
ground truth, or manufacture an accuracy percentage when there is no reviewed
answer key. Source metadata supplied by the user is an assumption, not verified
external identity. Error/accuracy metrics requiring reference answers must be
marked unavailable until those references exist.

## Moving an exploratory case into research

Preserve its inputs and traces, independently review the task, claim scopes,
source policy and expected answers, resolve annotation disagreements, assign a
development/evaluation split, and freeze a version. Keep the private answer key
outside the agent context. Selecting a case because a model failed on it is
useful for discovery, but does not make it an unbiased held-out evaluation case.

The first suggested extension is one question-answering task with pasted
evidence and one explicit withdrawal, showing before/after answers and the
evaluation basis. It should follow scientific review rather than be treated as
new empirical support for the paper.
