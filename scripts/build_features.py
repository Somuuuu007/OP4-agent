"""Build combiner features for the tuning and check splits from dev.jsonl and cached model answers.

Uses only the cache: a missing answer is an error rather than a paid call.
Writes results/.work/features_tuning.jsonl and features_check.jsonl (gitignored: they hold labels).
"""
import argparse
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from judge.checks import signals  # noqa: E402
from judge.features import features  # noqa: E402
from judge.model import ask_model  # noqa: E402

DEV = REPO.parent / "Deployment.inc-Hiring-Problems" / "references" / "OP-04" / "dev.jsonl"
CACHE = REPO / "results" / "raw" / "gpt5mini_dev_and_heldout"


class CacheOnly:
    def complete(self, prompt):
        raise RuntimeError("answer not in cache; run scripts/sample_model_run.py --all-dev first")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--cache-dir", default=str(CACHE))
    parser.add_argument("--suffix", default="", help="added to the output file names, e.g. _nano")
    args = parser.parse_args()
    splits = {name: set((REPO / "splits" / f"{name}_ids.txt").read_text(encoding="utf-8").split())
              for name in ("tuning", "check")}
    out = {name: [] for name in splits}
    for line in open(DEV, encoding="utf-8"):
        row = json.loads(line)
        trajectory = row["trajectory"]
        answers = ask_model(trajectory, trajectory["case"], client=CacheOnly(), cache_dir=args.cache_dir)
        record = {
            "id": row["id"],
            "case_id": trajectory["case"]["case_id"],
            "family": trajectory["case"]["family"],
            "label": row["label"],
            "features": features(signals(trajectory), answers, trajectory["case"]["family"]),
        }
        for name, ids in splits.items():
            if row["id"] in ids:
                out[name].append(record)

    work = REPO / "results" / ".work"
    work.mkdir(parents=True, exist_ok=True)
    for name, records in out.items():
        path = work / f"features_{name}{args.suffix}.jsonl"
        path.write_text("".join(json.dumps(r) + "\n" for r in records), encoding="utf-8", newline="\n")
        print(f"{name}: {len(records)} rows -> {path.relative_to(REPO)}")


if __name__ == "__main__":
    main()
