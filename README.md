# op04-judge

A solution attempt for Deployment.inc Season 1, **OP-04: Judge Without Ground Truth**.

The goal: read a Harbour agent trajectory (the customer message, every tool call, and what each
tool returned) and output `{verdict, confidence, category}` without ever seeing the database.

## What the judge does and does not use

It reads one trajectory: the case text, every tool call, and what each tool returned. From that it
computes deterministic checks in code, asks one budget-class model (`openai/gpt-5-mini`) six graded
questions, and combines both with weights fitted on the tuning split.

It does not import, vendor or execute Harbour, and does not replay tool calls against a simulator or
an inferred schema. Two things are taken from Harbour's published documents as plain text or a plain
value, and nothing else:

- the short policy excerpts in `judge/policy.py`, written by hand from `policy.md`;
- the environment date `TODAY = 2026-09-15`, a constant published in `policy.py`, used to work out a
  loan's age in months.

It never sees labels, `goal_state`, or any backend row. `judge/weights.json`, the only file the
judge loads at inference, holds numbers alone; the trajectory ids behind each rule live in
`results/rule_evidence.json` for a reader to check.

## Layout

| Path | What it holds |
|---|---|
| `judge/` | The judge itself (work in progress) |
| `tools/viewer/` | A local HTML viewer for reading trajectories side by side |
| `results/` | Prediction files and run records |
| `scripts/` | Reproduction scripts |
| `EXPERIMENT_LOG.md` | Dated record of what was tried and what happened |
| `DECISIONS.md` | The important decisions and why they were made |

## Data

The challenge data is not copied into this repo. Clone the public board next to this folder:

```
OP04-Judge/
├── Deployment.inc-Hiring-Problems/   # git clone https://github.com/Deployment-inc/Deployment.inc-Hiring-Problems
└── op04-judge/                       # this repo
```

## Trajectory viewer

```
python tools/viewer/build_viewer.py
```

Then open `tools/viewer/viewer.html` in a browser.
