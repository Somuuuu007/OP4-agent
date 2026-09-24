"""Check that nothing held out ever reached the splits the judge was fitted and checked on.

The tuning and check splits must come from dev.jsonl alone, must not overlap, and must contain no
held-out id. Cases are also checked, not only trajectories: a case whose four trajectories straddle
the two splits would leak siblings across them.
"""
import argparse
import json
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
DEFAULT_BOARD = REPO.parent / "Deployment.inc-Hiring-Problems" / "references" / "OP-04"


def ids(path):
    with open(path, encoding="utf-8") as f:
        return {json.loads(line)["id"] for line in f if line.strip()}


def split_ids(name):
    path = REPO / "splits" / f"{name}_ids.txt"
    return {line.strip() for line in path.read_text(encoding="utf-8").splitlines() if line.strip()}


def case_of(trajectory_id):
    return trajectory_id.split("::", 1)[-1].split("#", 1)[0]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--board", default=str(DEFAULT_BOARD))
    args = parser.parse_args()
    board = Path(args.board)

    dev, held_out = ids(board / "dev.jsonl"), ids(board / "heldout.jsonl")
    tuning, check = split_ids("tuning"), split_ids("check")
    shared_cases = {case_of(i) for i in tuning} & {case_of(i) for i in check}

    print(f"tuning {len(tuning)} + check {len(check)} = {len(tuning | check)} of {len(dev)} dev")
    print(f"every split id comes from dev: {(tuning | check) <= dev}")
    print(f"held-out ids in the splits:    {len((tuning | check) & held_out)}")
    print(f"tuning/check trajectory overlap: {len(tuning & check)}")
    print(f"cases on both sides of the split: {len(shared_cases)}")

    ok = ((tuning | check) <= dev and not (tuning | check) & held_out
          and not tuning & check and not shared_cases)
    raise SystemExit(0 if ok else 1)


if __name__ == "__main__":
    main()
