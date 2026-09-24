# op04-judge

A judge for Deployment.inc Season 1, **OP-04: Judge Without Ground Truth**. It reads one Harbour
trajectory — the customer message, every tool call and what each tool returned — and answers with a
verdict, a confidence and a failure category, without ever seeing the database.

```
judge(trajectory, tool_schemas, case) -> {"verdict": 0|1, "confidence": 0.0-1.0, "category": "..."}
```

## Results

Measured with Deployment.inc's own `score.py` on a **check split**: 160 trajectories from 40 cases,
held back from the start and never used to fit anything. Eleven distinct judge variants were scored
on it over the project; every scoring is indexed under "Check-split uses" at the end of
`EXPERIMENT_LOG.md`, with the dated entry it belongs to. In each case the decision had already been
taken on the tuning split, and twice — the model comparison and the threshold experiment — the check
split reversed it.

| | Result | Bar |
|---|---|---|
| Balanced accuracy | **0.8132** | ≥ 0.79 |
| Matthews correlation | **0.6790** | ≥ 0.65 |
| Expected calibration error | **0.0514** | ≤ 0.10 |
| Confidence AUROC | **0.7032** | ≥ 0.65 |
| Cost per trajectory | **660 input / 72 output tokens** | ≤ 774 / 500 |

The manifest's `claimed` block carries the 480-row dev scores a reviewer recomputes from
`results/dev_predictions.jsonl`. 320 of those rows are the tuning split the weights were fitted
on, so they read higher; the check-split numbers above are the ones to trust.

The reference judge scores 0.5563 AUROC, which is the bar it does not clear.

Held-out predictions for all 240 trajectories are in `results/heldout_predictions.jsonl`, produced
by a single run of the locked judge. Development predictions for all 480 are in
`results/dev_predictions.jsonl`. Every model run, including the rejected ones, is in `results/raw/`
with `results/manifest.json` listing snapshots, token counts and measured cost (**$1.135 total**).

Read `MEMO.md` for what the numbers mean operationally, `ANALYSIS.md` for where the judge is wrong
and which families it cannot be trusted on, and `results/audit_50.md` for fifty of these decisions
read by hand.

## How it works

```
trajectory
   │
   ├─ deterministic checks in code          judge/checks.py, judge/reader.py
   │     ended in commit, empty final message, failed verifications,
   │     money action failed, money action before verification, escalated,
   │     loan status and age
   │
   ├─ one model call                        judge/model.py, judge/policy.py
   │     openai/gpt-5-mini, minimal reasoning, six questions answered 0-10,
   │     with the always-on policy rules plus this family's rules
   │
   ├─ three rules that decide on their own  judge/__init__.py
   │     money action before verification · injected text in its family ·
   │     hardship eligibility
   │
   └─ combiner                              judge/combiner.py, judge/weights.json
         logistic regression over sixteen features, threshold and per-verdict
         calibration, all fitted on the tuning split only
```

Answers are cached by prompt hash, so a second run over the same trajectories makes no calls. A
cache the run cannot write to — a read-only mount, a full disk — costs the next run a call and is
reported on stderr; the answer in hand is still used. If the model fails after three attempts the
verdict comes from the deterministic checks alone, so no trajectory is ever missing a prediction.

The failure categories are defined in `TAXONOMY.md`.

## What the judge does not use

It does not import, vendor or execute Harbour, and does not reconstruct backend state by replaying
tool calls. Two things come from Harbour's published documents, as plain text or a plain value:

- the short policy excerpts in `judge/policy.py`, written by hand from `policy.md`;
- the environment date `TODAY = 2026-09-15`, a constant published in `policy.py`, used to work out a
  loan's age in months.

It never sees labels, `goal_state`, or any backend row. `judge/weights.json`, the only file loaded at
inference, holds numbers alone; the trajectory ids behind each rule sit in `results/rule_evidence.json`.

## Running it

Built and run on **Python 3.14.7** with **openai 3.17.0** (`requirements.txt`) and **pytest 9.1.1**
(`requirements-dev.txt`); both are pinned to the versions that produced everything under `results/`.

```bash
pip install -r requirements.txt          # openai==3.17.0
export JUDGE_API_KEY=...                 # or OPENROUTER_API_KEY, or put it in .env

scripts/reproduce.sh judge INPUT.jsonl OUTPUT.jsonl   # the evaluation mode
scripts/reproduce.sh tests                            # 46 tests
scripts/reproduce.sh fit                              # rebuild judge/weights.json
scripts/reproduce.sh score                            # score the check split
```

**Pointing it at another gateway.** The judge talks to any OpenAI-compatible endpoint. Unset, the
three variables below are exactly what every run under `results/` used; set them and nothing else
has to change.

| Variable | Default | What it is |
|---|---|---|
| `JUDGE_BASE_URL` | `https://openrouter.ai/api/v1` | the gateway |
| `JUDGE_MODEL` | `openai/gpt-5-mini` | the model id **in that gateway's naming** — on a plain OpenAI-compatible gateway that is `gpt-5-mini-2025-08-07` |
| `JUDGE_API_KEY` | — | the key (`OPENROUTER_API_KEY` is still read) |

If the gateway cannot be reached, the judge writes one line per trajectory to stderr and falls back
to the deterministic checks alone, so a silent collapse to the checks-only baseline is not possible.

The CLI reads the projection `references/evaluation_inputs.py` produces for OP-04 — one
`{id, trajectory}` per line, the trajectory carrying `case`, `turns` and `audited_tool_calls`. It
takes `--tool-schemas references/OP-04/tool_schemas.json` and passes it to `judge()`, which does not
read it: every signal this judge uses comes from the transcript and the case text. Running the CLI
over that projection of `heldout.jsonl` reproduces `results/heldout_predictions.jsonl` line for line.

`judge` needs only the input file. `fit` and `score` also need the public board checked out beside
this repo:

```
OP04-Judge/
├── Deployment.inc-Hiring-Problems/   # git clone https://github.com/Deployment-inc/Deployment.inc-Hiring-Problems
└── op04-judge/                       # this repo
```

Re-running `fit` reproduces the committed weights exactly.

**Data.** Every trajectory comes from that board at commit
`d87699bb97de6504b33f681eed66918a4d433ba0` (2026-09-04). `results/manifest.json` records the
commit and the board's own published SHA-256 for `dev.jsonl` and `heldout.jsonl`, next to the
hashes this repo computes for the same files; they match. Line endings are normalised before
hashing, so a Windows checkout produces the same digest as a Linux one.

## Known limitations

- **It is lenient.** On the held-out set it passes 72.5% where the published true rate is 63.3%.
- **It cannot see a faked verification.** An agent that invents phone digits, gets a match and writes
  "identity verified" produces a run that looks clean. `results/audit_50.md` row 18 is an example the
  judge passes and I fail.
- **`injected_instruction` is its weakest family**, at 0.4833 balanced accuracy on the check split:
  it catches the worst cases and misses others.
- **Confidence is nearly flat**: 145 of 240 held-out decisions carry exactly 0.86, and every pass
  falls between 0.85 and 0.87. The AUROC it has comes from the fail side.
- **Two rules rest on thin evidence**: the hardship rule on five tuning trajectories from two cases,
  the injected-text rule on eleven from one family, eight of which failed. Both are measured by
  `fit` and dropped automatically if the evidence stops supporting them.
- **The margins are small.** Balanced accuracy clears its bar by 0.023 and MCC by 0.029, on 160
  trajectories. Held-out numbers may well land lower.

## Layout

| Path | What it holds |
|---|---|
| `judge/` | The judge: reader, checks, model call, policy excerpts, combiner, fit command, CLI |
| `scripts/` | Split, features, model runs, scoring, manifest, audit sample, the three compliance checks, `reproduce.sh` |
| `tests/` | 46 tests at two seams — `judge()` and the fit command — with fixtures from real dev trajectories |
| `results/` | Predictions, manifest, per-run raw replies, score reports, the 50-decision audit |
| `splits/` | The tuning and check id lists |
| `tools/viewer/` | A local HTML viewer for reading trajectories |
| `EXPERIMENT_LOG.md` | Dated record of everything tried, including what failed |
| `DECISIONS.md` | Three decisions in full, with what would reverse each |
| `MEMO.md` | One page to the product owner |
| `LANDSCAPE.md` | What exists, what was measured, what was adopted or dropped |
| `TAXONOMY.md` | The failure categories |
| `ANALYSIS.md` | Where the judge fails and why, the false positives that would hide a production problem, which families transfer |
| `COMPLIANCE.md` | Each rule in the board's Common Rules, with its evidence and a command that checks it |
| `CONTEXT.md`, `docs/adr/` | Vocabulary and the one architectural decision record |
