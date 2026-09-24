"""Check that the prediction files cover every trajectory, with nothing dropped and nothing added.

Cherry-picking a subset of cases would show up here as a missing count. The held-out run's cached
replies are also counted by day, because a best-of-N would show up as more than one batch.
"""
import argparse
import json
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
DEFAULT_BOARD = REPO.parent / "Deployment.inc-Hiring-Problems" / "references" / "OP-04"
HELD_OUT_CACHE = REPO / "results" / "raw" / "gpt5mini_dev_and_heldout"


def ids(path):
    with open(path, encoding="utf-8") as f:
        return {json.loads(line)["id"] for line in f if line.strip()}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--board", default=str(DEFAULT_BOARD))
    args = parser.parse_args()
    board = Path(args.board)

    failed = False
    for split, predictions in (("dev", "dev_predictions"), ("heldout", "heldout_predictions")):
        gold = ids(board / f"{split}.jsonl")
        ours = ids(REPO / "results" / f"{predictions}.jsonl")
        missing, extra = gold - ours, ours - gold
        print(f"{split}: {len(gold)} trajectories -> {len(ours)} predictions "
              f"| missing {len(missing)} | extra {len(extra)}")
        failed = failed or missing or extra

    held_out_files = list(REPO.glob("results/heldout*predictions*.jsonl"))
    print(f"held-out prediction files: {len(held_out_files)} "
          f"({', '.join(p.name for p in held_out_files)})")

    days = Counter()
    for path in HELD_OUT_CACHE.glob("*.json"):
        stamp = json.loads(path.read_text(encoding="utf-8")).get("timestamp")
        if stamp:
            days[stamp[:10]] += 1
    print("cached replies by day:", dict(sorted(days.items())))

    raise SystemExit(1 if failed else 0)


if __name__ == "__main__":
    main()
