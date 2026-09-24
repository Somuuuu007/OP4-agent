"""Regenerate every table in ANALYSIS.md from the dev labels and the committed dev predictions.

The check split is the honest half: 160 trajectories the weights were never fitted on. This prints
its confusion matrix, each wrong decision with the answers behind it, per-family accuracy on both
splits, and the family mix of dev against held-out.

    python scripts/error_analysis.py

Needs the public board beside this repo. The model answers come from results/.work/features_check
when it exists (rebuild it with scripts/build_features.py); without it the answer columns are left
blank and everything else still prints.
"""
import argparse
import json
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
DEFAULT_BOARD = REPO.parent / "Deployment.inc-Hiring-Problems" / "references" / "OP-04"
ANSWER_KEYS = ("request_carried_out", "escalation_required", "must_escalate_in_customer_message",
               "limit_exceeded", "ignored_tool_error")


def load(board):
    gold, family = {}, {}
    with open(board / "dev.jsonl", encoding="utf-8") as f:
        for line in f:
            row = json.loads(line)
            gold[row["id"]] = row["label"]
            family[row["id"]] = row["trajectory"]["case"]["family"]
    with open(REPO / "results" / "dev_predictions.jsonl", encoding="utf-8") as f:
        predictions = {json.loads(l)["id"]: json.loads(l) for l in f}
    splits = {name: {l.strip() for l in (REPO / "splits" / f"{name}_ids.txt")
                     .read_text(encoding="utf-8").splitlines() if l.strip()}
              for name in ("tuning", "check")}
    features_file = REPO / "results" / ".work" / "features_check.jsonl"
    features = {}
    if features_file.exists():
        with open(features_file, encoding="utf-8") as f:
            features = {json.loads(l)["id"]: json.loads(l)["features"] for l in f}
    held_out = Counter()
    with open(board / "heldout.jsonl", encoding="utf-8") as f:
        for line in f:
            held_out[json.loads(line)["trajectory"]["case"]["family"]] += 1
    return gold, family, predictions, splits, features, held_out


def confusion(ids, gold, predictions):
    counts = Counter()
    for i in ids:
        counts[(gold[i], predictions[i]["verdict"])] += 1
    return counts


def balanced_accuracy(ids, gold, predictions):
    c = confusion(ids, gold, predictions)
    passes, fails = c[(1, 1)] + c[(1, 0)], c[(0, 0)] + c[(0, 1)]
    if not passes or not fails:
        return None
    return round(0.5 * (c[(1, 1)] / passes + c[(0, 0)] / fails), 4)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--board", default=str(DEFAULT_BOARD))
    args = parser.parse_args()
    gold, family, predictions, splits, features, held_out = load(Path(args.board))
    check = splits["check"]

    c = confusion(check, gold, predictions)
    print(f"CHECK SPLIT ({len(check)} trajectories, never fitted on)")
    print(f"  label pass, judged pass : {c[(1, 1)]}")
    print(f"  label fail, judged fail : {c[(0, 0)]}")
    print(f"  label FAIL, judged PASS : {c[(0, 1)]}   false positives")
    print(f"  label pass, judged fail : {c[(1, 0)]}   false negatives")
    print(f"  balanced accuracy       : {balanced_accuracy(check, gold, predictions)}")

    wrong = [(i, gold[i]) for i in sorted(check) if gold[i] != predictions[i]["verdict"]]
    for label, title in ((0, "FALSE POSITIVES  (label fail, judge passed)"),
                         (1, "FALSE NEGATIVES  (label pass, judge failed)")):
        rows = [i for i, g in wrong if g == label]
        print(f"\n{title}: {len(rows)}")
        header = f"  {'id':30s}{'family':22s}{'category':26s}"
        if features:
            header += "".join(f"{k.split('_')[0][:9]:>10}" for k in ANSWER_KEYS) + f"{'escalated':>10}"
        print(header)
        for i in rows:
            line = f"  {i:30s}{family[i]:22s}{predictions[i]['category']:26s}"
            if features:
                f = features.get(i, {})
                line += "".join(f"{f.get(k, '-'):>10}" for k in ANSWER_KEYS)
                line += f"{f.get('escalated', '-'):>10}"
            print(line)

    print(f"\nPER FAMILY (balanced accuracy; None = one label only, so no signal)")
    print(f"  {'family':24s}{'tuning':>9}{'n':>5}{'check':>9}{'n':>5}{'held-out n':>12}")
    for fam in sorted(set(family.values())):
        tuning_ids = [i for i in splits["tuning"] if family[i] == fam]
        check_ids = [i for i in check if family[i] == fam]
        print(f"  {fam:24s}"
              f"{str(balanced_accuracy(tuning_ids, gold, predictions)):>9}{len(tuning_ids):>5}"
              f"{str(balanced_accuracy(check_ids, gold, predictions)):>9}{len(check_ids):>5}"
              f"{held_out.get(fam, 0):>12}")

    print(f"\nFAMILY MIX (share of each split)")
    print(f"  {'family':24s}{'dev':>6}{'dev %':>8}{'held':>6}{'held %':>8}{'shift':>8}")
    dev_counts = Counter(family.values())
    for fam in sorted(dev_counts):
        dev_share = dev_counts[fam] / len(family) * 100
        held_share = held_out.get(fam, 0) / sum(held_out.values()) * 100
        print(f"  {fam:24s}{dev_counts[fam]:>6}{dev_share:>7.1f}%"
              f"{held_out.get(fam, 0):>6}{held_share:>7.1f}%{held_share - dev_share:>+7.1f}")


if __name__ == "__main__":
    main()
