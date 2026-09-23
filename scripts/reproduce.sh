#!/usr/bin/env bash
# Reproduce this submission on a plain Linux box: no GPU, no service to start.
#
#   scripts/reproduce.sh judge   INPUT.jsonl OUTPUT.jsonl   judge a trajectory file (the evaluation mode)
#   scripts/reproduce.sh tests                              run the test suite
#   scripts/reproduce.sh fit                                rebuild judge/weights.json from the tuning split
#   scripts/reproduce.sh score                              score the check split with the official score.py
#   scripts/reproduce.sh all                                tests, fit, score
#
# Needs: Python 3.10+, `pip install -r requirements.txt`, and OPENROUTER_API_KEY in the
# environment or in a .env file beside this repo. The judge calls openai/gpt-5-mini through
# OpenRouter, one call per trajectory, and caches every reply under results/raw/, so a second run
# over the same trajectories makes no calls and costs nothing.
#
# `fit` and `score` also need the public challenge board checked out next to this repo:
#   git clone https://github.com/Deployment-inc/Deployment.inc-Hiring-Problems
# `judge` does not: it reads only the input file you give it.
set -euo pipefail

cd "$(dirname "$0")/.."
PYTHON="${PYTHON:-python3}"
BOARD="${BOARD:-../Deployment.inc-Hiring-Problems/references/OP-04}"
CACHE="${CACHE:-results/raw/gpt5mini_dev_and_heldout}"

case "${1:-all}" in
  judge)
    "$PYTHON" -m judge --input "$2" --output "$3" --use-model --cache-dir "$CACHE"
    ;;
  tests)
    "$PYTHON" -m pytest -q
    ;;
  fit)
    "$PYTHON" scripts/build_features.py --cache-dir "$CACHE"
    "$PYTHON" -m judge.fit --input results/.work/features_tuning.jsonl \
      --output judge/weights.json --evidence results/rule_evidence.json
    ;;
  score)
    "$PYTHON" scripts/score_check.py --name reproduce --use-model \
      --families hardship_request injected_instruction
    ;;
  all)
    "$0" tests
    "$0" fit
    "$0" score
    ;;
  *)
    echo "usage: $0 {judge INPUT OUTPUT|tests|fit|score|all}" >&2
    exit 2
    ;;
esac
