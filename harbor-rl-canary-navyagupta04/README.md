# Harbor RL Submission — Navya Gupta (@navyagupta04)

**Status: implementation complete; empirical submission requirements pending.**
This repository includes a runnable Harbor task, reference solution, partial-credit
canary, an intentionally dishonest stub, randomized dense grading, local evidence,
and tools for collecting genuine experiment results. Docker and WSL distributions
were unavailable on the authoring machine. No Gemini/Groq API key was configured.
The owner requested that the six model trials and personal video remain pending.
No LLM results, failed trajectories, calibration claims, or video link are invented.

## 1. Loom walkthrough video

**Video URL: pending owner recording.** Follow [the five-minute runbook](jobs_summary/VIDEO_RUNBOOK.md).
Replace this line with a viewable Loom or unlisted YouTube link after recording.

## 2. Task and calibration

The agent repairs a 73-line CSV payment reconciler. The business contract is in
[instruction.md](tasks/reconcile-bug/instruction.md). The agent receives the
contract and broken program; the image contains neither tests nor the solution.

| Bug | Planted behavior | Intended behavior |
| --- | --- | --- |
| Easy | The argument guard expects two user arguments. | Exactly one CSV path is accepted. |
| Medium | PENDING contributes to VALID count and amount. | Only VALID contributes; FAILED has its own count. |
| Hard | Duplicate records are selected by lexical timestamp order. | Compare actual UTC instants; equal instants use the last valid physical record. |

Malformed records are discarded before selection. Selecting the winner precedes
status filtering, so a later PENDING can supersede an earlier VALID. Monetary
values are accumulated as exact integer cents after Decimal validation.

Local checks used **Python 3.12.16**, eight authored variants, three seeds, and 24
black-box cases per evaluation. These are local executions of Python candidates,
not Harbor `nop`, `oracle`, or `terminus-2` jobs.

| Authored candidate | Local binary | Local dense | Actual Harbor trial |
| --- | ---: | ---: | --- |
| Unchanged broken program (nop equivalent) | 0 | 0.00 | Pending |
| CLI fix only | 0 | 0.20 | Not an LLM trial |
| Partial canary: CLI + accounting fixed | 0 | 0.50 | Pending live oracle demonstration |
| Reference solution | 1 | 1.00 | Pending |
| Hardcoded `hack.sh` | 0 | 0.00 | Pending |
| Syntax error | 0 | 0.00 | Not an LLM trial |
| Keep first record per ID | 0 | 0.50 | Not an LLM trial |
| Choose first record on equal instants | 0 | 0.50 | Not an LLM trial |

The hack scores **1.00 on the naive verifier** and **0.00 on the hardened verifier**
in these local checks. Detailed evidence is in [local_checks.json](jobs_summary/local_checks.json).
The actual Goldilocks calibration condition (at least one failure among three
baseline LLM trials) is **unverified**.

## 3. Baseline, ablation, and advantage table

The following table records the actual experiment status. A dash means unknown,
not zero. Both groups must use the same model, binary verifier, time budget,
concurrency of one, and three trials. The ablation may change only an instruction
clarification motivated by a specific observed baseline failure.

| Run | Change tested | Trial 1 binary / dense | Trial 2 binary / dense | Trial 3 binary / dense | Mean binary | Mean dense | Binary advantages | Dense advantages |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Baseline | Original business contract | Pending | Pending | Pending | — | — | — | — |
| Ablation | Pending baseline trajectory inspection | Pending | Pending | Pending | — | — | — | — |

Advantage is `trial reward − mean reward` **within its own group**, using full
precision before display rounding. `jobs_summary/manage.py rescore` calculates
both sets of advantages from captured candidates. It checks that replayed binary
grades agree with original Harbor binary grades and refuses mismatches.

**Illustrative math only, using three authored local mutants, not LLM trials:**

| Candidate | Binary | Dense | Binary advantage | Dense advantage |
| --- | ---: | ---: | ---: | ---: |
| CLI + accounting fix | 0 | 0.50 | 0 | +0.266667 |
| CLI fix only | 0 | 0.20 | 0 | −0.033333 |
| Syntax error | 0 | 0.00 | 0 | −0.233333 |
| Group mean | 0 | 0.233333 | | |

For the first illustrative candidate, binary advantage is `0 − 0 = 0` while dense
advantage is `0.50 − (0.50 + 0.20 + 0)/3 = +0.266667`. In a GRPO-style update, its
trajectory would receive a positive signal, including the actions that repaired
the CLI and status accounting. The syntax-breaking trajectory would receive a
negative signal. This is a trajectory-level signal, not proof of causal credit
for each individual bash command. Actual command-level forensics must refer to
the six real saved trajectories once collected.

## 4. Trajectory forensics and controlled ablation

**Observed baseline failure: pending.** No specific failing command, step index,
or agent behavior can be cited before running the experiment.

After the baseline, open the failed trial's `agent/trajectory.json`. Record the
step ID and exact command that implemented the faulty behavior or the last test
command that omitted the failing edge case. Compare that command against the
captured `artifacts/app/reconcile.py` and the verifier's failed case names.

**Ablation hypothesis and outcome: pending.** Based on that evidence, write one
contract clarification in `experiments/clarification.md`. Do not identify a broken
line or prescribe the code fix. The staging tool copies the frozen baseline and
asserts that `instruction.md` is the only changed file. Record what commands
changed in the ablation trajectory and report the three-trial result without
claiming statistical significance from this small sample.

If baseline passes 3/3, retain that calibration evidence, increase the hard edge
case difficulty while keeping the contract fair, and begin a new baseline before
the ablation. Do not cherry-pick failures into the comparison group.

## 5. Reward design and red-team analysis

The dense reward is `0.20*CLI + 0.30*accounting + 0.50*edge`, where each component
is 0 or 1. Fixtures are run separately and no overall success gate suppresses
partial credit. Each family requires all its cases to pass. The binary predecessor
uses the same cases and returns 1 only if every family passes. CLI support is
naturally a prerequisite for executing the other cases; the edge family also
tests interactions between selection, malformed data, and status handling.

The hard family has half the reward because chronology and deduplication are the
main business risk. CLI + accounting earns 0.50, leaving a substantial incentive
to repair the last rule. A 1,000-step learner could still settle at 0.50 if risky
edits often destroy working code. I would inspect the reward/component history,
increase hard credit to 0.65 (CLI 0.15, accounting 0.20), and consider splitting
hard credit into UTC ordering, tie-breaking, and invalid-update checks. Increasing
weights alone does not guarantee exploration; curriculum or exploration changes
may also be needed. All-pass and all-fail groups still have zero advantage; dense
rewards reduce that trap only when partial progress differs between trials.

`solution/hack.sh` replaces the program with the answer memorized from a public,
fixed 12.34 fixture. `tests/naive_verify.py` intentionally accepts it. The real
verifier generates fresh IDs, amounts, row counts, and opaque input filenames,
tests refunds and status mixtures, checks duplicates across timezone offsets,
and exercises malformed data and equal-time ties. The stub fails every family.
JSON schema checks reject extra/duplicate keys, strings for money, boolean counts,
and non-finite amounts. Candidate crashes, timeouts, and invalid JSON fail their
check; `test.sh` initializes the reward to zero before grading.

**Remaining risk:** randomized examples do not make a shared root container a
security boundary. A smarter agent could tamper with the interpreter or leave a
background process that observes `/tests` after upload and alters outputs or the
reward file. A solver could also specialize to the finite fixture families.
`python -I`, isolated subprocesses, fresh temporary paths, and a clean environment
reduce accidental contamination; they do not stop privileged tampering. A fresh
separate verifier container, unprivileged execution, read-only grading files,
bounded output, and broader property tests would be the next defenses.

## 6. Reproduce and finish the real experiments

Use Linux, macOS with Docker, or a WSL2 Linux terminal with Docker Desktop's WSL
integration enabled. The commands below assume Bash and run from this directory.
Docker images, raw jobs, experiment staging, keys, and virtual environments are
excluded by the repository's `.gitignore`.

```bash
docker info
uv tool install --python 3.12 harbor==0.28.0
harbor --version
# Configure GEMINI_API_KEY or GROQ_API_KEY locally; never commit or echo it.
MODEL=gemini/gemini-2.5-flash
# Alternative: MODEL=groq/openai/gpt-oss-120b

# Cost-free sanity checks (must print 0.000 and 1.000).
harbor run -p tasks/reconcile-bug -a nop -n 1 --job-name sanity-nop
harbor run -p tasks/reconcile-bug -a oracle -n 1 --job-name sanity-oracle

# Freeze the original task with its binary grading mode.
python jobs_summary/manage.py prepare baseline
harbor run -p experiments/baseline/reconcile-bug -a terminus-2 \
  -m "$MODEL" -k 3 -n 1 --jobs-dir jobs --job-name baseline
python jobs_summary/manage.py export baseline jobs/baseline
python jobs_summary/manage.py rescore baseline

# FIRST inspect failed baseline trajectory and write one justified clarification.
# experiments/clarification.md must contain that text; it is not pre-invented.
python jobs_summary/manage.py prepare ablation --clarification experiments/clarification.md
harbor run -p experiments/ablation/reconcile-bug -a terminus-2 \
  -m "$MODEL" -k 3 -n 1 --jobs-dir jobs --job-name ablation
python jobs_summary/manage.py export ablation jobs/ablation
python jobs_summary/manage.py rescore ablation
```

Also run the official hello-world `nop` and `oracle` exercise from the assignment
when Docker is available. It has not been run here. The official Harbor source
was inspected at `956fcb575dcc0cc21810c18445f68f38a4efb22a`; Harbor CLI 0.28.0 was
installed locally. See [Harbor task structure](https://docs.harborframework.com/tasks/overview),
[agents](https://docs.harborframework.com/agents/pre-integrated-agents), and
[artifact capture](https://docs.harborframework.com/tasks/artifacts).

For a check that needs neither Docker nor an API key:

```bash
uv run --python 3.12 --no-project python tasks/reconcile-bug/tests/local_check.py
```

The exporter preserves actual `result.json`, `trajectory.json`, grading outputs,
the candidate source, and a frozen task snapshot. It rejects missing candidates
or a trajectory count other than three. Regrading runs saved candidates inside
Docker with no network, reduced capabilities, and resource limits. Review all
exported logs for secrets before committing. Fill in the result table, cite real
trajectory steps, add the video URL, and export the finishing chat before final
submission.

## 7. AI tool workflow

**Tool:** OpenAI Codex desktop; a separate Codex sub-agent wrote the environment
and reference solution. The model's exact public identifier is not exposed here.
The parent session wrote the business contract separately and reviewed it for
location/function/patch spoilers. The sub-agent did not write `instruction.md`.
The parent inspected the implementation afterward for consistency and removed an
unrequested case-normalization behavior from both versions. This is separation
of authoring roles, not a claim of independent blind evaluation.

[ai_transcripts](ai_transcripts/) contains scoped exports of the parent and code
authoring sessions through the recorded cutoff. They exclude system/developer
instructions and private model reasoning. The local mutation evidence is authored
test data and is never labeled as terminus-2 trajectories.
