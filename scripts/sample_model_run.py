"""Call the real model on a small sample of tuning-split trajectories and report tokens and cost.

Answers are cached in results/model_cache/, so running this again costs nothing.
"""
import argparse
import hashlib
import json
import random
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from judge.model import ask_model, build_prompt  # noqa: E402
from judge.openrouter import OpenRouterClient  # noqa: E402

DEV = REPO.parent / "Deployment.inc-Hiring-Problems" / "references" / "OP-04" / "dev.jsonl"
CACHE = REPO / "results" / "model_cache"
SEED = 2026


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("-n", type=int, default=10, help="how many tuning trajectories")
    args = parser.parse_args()

    tuning = sorted((REPO / "splits" / "tuning_ids.txt").read_text(encoding="utf-8").split())
    sample = set(random.Random(SEED).sample(tuning, args.n))
    rows = [json.loads(line) for line in open(DEV, encoding="utf-8")]
    rows = [r for r in rows if r["id"] in sample]

    client = OpenRouterClient()
    for row in rows:
        trajectory = row["trajectory"]
        answers = ask_model(trajectory, trajectory["case"], client=client, cache_dir=CACHE)
        print(row["id"], answers)

    records = []
    for row in rows:
        prompt = build_prompt(row["trajectory"], row["trajectory"]["case"])
        h = hashlib.sha256(prompt.encode("utf-8")).hexdigest()[:16]
        records.append(json.loads((CACHE / f"{row['trajectory']['case']['case_id']}_{h}.json").read_text(encoding="utf-8")))
    n = len(records)
    total_in = sum(r["reply"]["input_tokens"] for r in records)
    total_out = sum(r["reply"]["output_tokens"] for r in records)
    costs = [r["reply"]["cost"] for r in records if r["reply"]["cost"] is not None]
    print(f"\n{n} trajectories | avg input {total_in / n:.0f} tokens | avg output {total_out / n:.0f} tokens"
          f" | avg cost ${sum(costs) / max(len(costs), 1):.6f} | snapshot {records[0]['reply']['snapshot']}")


if __name__ == "__main__":
    main()
