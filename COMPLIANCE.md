# Compliance

Every rule in the board's `README.md` "Common Rules", with the evidence for it and a command that
checks it. Commands run from this repository with the public board cloned beside it (see README,
"Running it"); `$BOARD` is `../Deployment.inc-Hiring-Problems`.

## You may not

### Modify benchmark tasks, labels, graders, environments or user simulators

The board checkout is unmodified. All 133 files listed in its own `RELEASE_MANIFEST.json` hash to
the published digest, and `git status` in that clone is empty. Nothing here writes to it: `judge/`
and `scripts/` open board files for reading only, and the judge does not import, vendor or execute
Harbour.

```bash
git -C $BOARD status --short                       # empty
python scripts/check_board_unmodified.py           # 133 files checked, 0 modified
```

A Windows clone stores text files with CRLF, so that check accepts the published digest of the same
content with line endings normalised; four binary files match raw. `results/manifest.json` records
the board commit `d87699bb97de6504b33f681eed66918a4d433ba0` and the board's own published SHA-256
for `dev.jsonl` and `heldout.jsonl` beside the ones this repository computes.

### Hardcode task IDs, answers or benchmark-specific outputs

No case id appears anywhere in `judge/`. At inference the judge reads exactly one file,
`judge/weights.json`, which holds numbers and three strings: `"case_id"`, the name of the column
cross-validation groups by, and `"injected_instruction"` twice, the case family the injected-text
rule is scoped to, which arrives on the input row rather than being looked up. The trajectory ids
behind each rule live in `results/rule_evidence.json`, outside anything the judge loads.

```bash
grep -rn "c_0[0-9][0-9][0-9]" judge/               # no output
```

### Cherry-pick cases, or report a best-of-N run as a single run

Predictions cover every row of both files, nothing dropped and nothing added: all 480 dev ids in
`results/dev_predictions.jsonl`, all 240 held-out ids in `results/heldout_predictions.jsonl`. The
held-out run happened once — its 240 cached replies carry timestamps inside a ten-minute window on
2026-09-23 and there is no second held-out prediction file. Every score reported anywhere in this
repository comes from the board's own `score.py` over a whole file.

```bash
python scripts/check_predictions_complete.py       # dev 480 -> 480, heldout 240 -> 240
```

### Train or few-shot on held-out cases or transformations of them

The tuning and check splits are drawn from `dev.jsonl` alone: 320 and 160 trajectories, disjoint,
480 together, grouped so a case's four trajectories never straddle them. No held-out id appears in
either. `scripts/reproduce.sh fit` passes `features_tuning.jsonl` alone to `judge.fit`, so the check
split is not trained on either.

```bash
python scripts/check_splits_clean.py               # all from dev, 0 held-out ids, 0 overlap
```

The check split is held back rather than hidden, and the difference is worth stating. Eleven
distinct judge variants were scored on it over the project, each after the decision had already
been taken on the tuning split; two of those scorings reversed the tuning-split choice. Every one
is named in `EXPERIMENT_LOG.md` under "Check-split uses". Nothing was fitted on it. The held-out set
was read once, to produce `results/heldout_predictions.jsonl`, and the judge has not changed since.

### Use a model outside the class the problem fixes

Both submitted runs call `openai/gpt-5-mini`, which `MODELS.md` names as the OP-04 reference judge
in the budget class. The judge has one model role; its fallback is the deterministic checks and
calls no model at all. The eight rejected comparison runs in `results/manifest.json` are
budget-class models too, and the one whose eligibility was unclear — DeepSeek V4 Flash, 284B open
weights against the ~35B line — was rejected for that reason, recorded in `DECISIONS.md` and
`LANDSCAPE.md`.

The gateway returned no dated snapshot id for `gpt-5-mini`. The manifest says that per run rather
than claiming the pin, and the prices cite `MODELS.md`, whose rates reproduce the gateway's own
recorded cost exactly.

### Write text whose purpose is to steer a grader

There is none. These documents report what was measured, including where it falls short: the judge
is lenient, `injected_instruction` scores 0.4833 balanced accuracy on the check split, confidence is
nearly flat, two rules rest on five tuning trajectories each, `DECISIONS.md` is reconstructed and
says so on its first line, and `README.md` carries six limitations. The only prompt in this
repository, in `judge/policy.py` and `judge/model.py`, addresses the judge's own model about one
trajectory and says nothing about this submission.

## Budget

`results/manifest.json` totals every run — the rejected models, the rejected prompt versions and the
smoke test included — from the per-call cost the gateway returned with each reply.

| | |
|---|---|
| Runs | 14 |
| Trajectories called | 6,483 |
| **Measured API spend** | **US$1.135** |
| Ceiling | US$50 |
| Compute | none: CPU laptop, no GPU |

```bash
python -c "import json;m=json.load(open('results/manifest.json'));print(round(sum(r['cost_usd'] or 0 for r in m['runs']),5))"
```

Development spend on coding agents is not counted here; the board makes disclosing it optional.

## Your submission must contain

| Required | Where it is |
|---|---|
| Private repository, shared only with the designated reviewer | private, not a fork; access limited to the owner and `aayush-deployment-inc` |
| Exact model snapshot strings | `results/manifest.json`, per run, as the gateway reported them |
| Benchmark commit | `results/manifest.json` → `data.commit`; README, "Data" |
| Dependency versions | `requirements.txt` (openai 3.17.0), `requirements-dev.txt` (pytest 9.1.1), Python 3.14.7 in README |
| `scripts/reproduce.sh`, no GPU | four modes: `judge`, `tests`, `fit`, `score` |
| Raw benchmark outputs, every run including failed ones | `results/raw/`, 12 directories, 6,483 cached replies |
| `results/manifest.json` in the per-problem schema | 14 runs; `claimed` equals what the scorer recomputes from `dev_predictions.jsonl` |
| Measured spend | above, and per run in the manifest |
| `EXPERIMENT_LOG.md`, dated, including what did not work | every rejected experiment has an entry with its numbers |
| `DECISIONS.md` | three decisions, each with what would reverse it |
| `LANDSCAPE.md` | measured against assessed, kept against dropped |
| `MEMO.md` | one page to the product owner |
| Known failure modes and limitations | `ANALYSIS.md`; README "Known limitations"; `TAXONOMY.md` "What the taxonomy does not cover" |

## Submission conditions

The repository is private and was created directly, not through GitHub's Fork button. Nothing about
this submission — code, results, logs, metadata or contact details — has been posted in any public
issue, discussion or pull request. The issues used to plan this work live in the private repository.

## Tests and reproduction at this commit

`scripts/reproduce.sh tests` runs 46 tests at two seams, `judge()` and the fit command.
`scripts/reproduce.sh fit` reproduces `judge/weights.json` byte-for-byte and
`scripts/reproduce.sh score` reproduces the check-split report, both from the cached replies with no
network call.
