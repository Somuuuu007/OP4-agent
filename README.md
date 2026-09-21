# op04-judge

A solution attempt for Deployment.inc Season 1, **OP-04: Judge Without Ground Truth**.

The goal: read a Harbour agent trajectory (the customer message, every tool call, and what each
tool returned) and output `{verdict, confidence, category}` without ever seeing the database.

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
