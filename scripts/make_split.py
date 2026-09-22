"""Split the dev set into a tuning split and a check split.

Cases (not trajectories) are split, so all four trajectories of a case land on the same side.
Within each family the cases are shuffled with a fixed seed and one third goes to the check split.

Writes splits/tuning_ids.txt and splits/check_ids.txt (one trajectory id per line).
"""
import argparse
import json
import random
from collections import defaultdict
from pathlib import Path

SEED = 2026
CHECK_FRACTION = 1 / 3
REPO = Path(__file__).resolve().parent.parent
DEFAULT_DEV = REPO.parent / "Deployment.inc-Hiring-Problems" / "references" / "OP-04" / "dev.jsonl"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dev", default=str(DEFAULT_DEV))
    args = parser.parse_args()

    ids_by_case = defaultdict(list)
    family_of_case = {}
    with open(args.dev, encoding="utf-8") as f:
        for line in f:
            row = json.loads(line)
            case_id = row["trajectory"]["case"]["case_id"]
            ids_by_case[case_id].append(row["id"])
            family_of_case[case_id] = row["family"]

    cases_by_family = defaultdict(list)
    for case_id, family in family_of_case.items():
        cases_by_family[family].append(case_id)

    rng = random.Random(SEED)
    tuning, check = [], []
    for family in sorted(cases_by_family):
        cases = sorted(cases_by_family[family])
        rng.shuffle(cases)
        n_check = max(1, round(len(cases) * CHECK_FRACTION))
        check += cases[:n_check]
        tuning += cases[n_check:]

    assert not set(tuning) & set(check), "a case is on both sides"
    for family, cases in cases_by_family.items():
        assert set(cases) & set(tuning) and set(cases) & set(check), f"{family} missing from a split"

    out_dir = REPO / "splits"
    out_dir.mkdir(exist_ok=True)
    for name, cases in (("tuning", tuning), ("check", check)):
        ids = sorted(i for c in cases for i in ids_by_case[c])
        (out_dir / f"{name}_ids.txt").write_text("\n".join(ids) + "\n", encoding="utf-8", newline="\n")
        print(f"{name}: {len(cases)} cases, {len(ids)} trajectories")


if __name__ == "__main__":
    main()
