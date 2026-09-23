"""Call the real model on dev trajectories and report tokens and cost.

By default a seeded sample of tuning-split trajectories; --all-dev runs every dev trajectory.
Answers are cached in results/model_cache/, so running this again costs nothing.
"""
import argparse
import hashlib
import json
import random
import sys
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from judge.model import ModelUnavailable, ask_model, build_prompt  # noqa: E402
from judge.openrouter import OpenRouterClient  # noqa: E402

DEV = REPO.parent / "Deployment.inc-Hiring-Problems" / "references" / "OP-04" / "dev.jsonl"
CACHE = REPO / "results" / "raw" / "gpt5mini_dev_and_heldout"
SEED = 2026


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("-n", type=int, default=10, help="how many tuning trajectories")
    parser.add_argument("--all-dev", action="store_true", help="run every dev trajectory instead")
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--model", default=None, help="OpenRouter model id (default: judge.openrouter.MODEL)")
    parser.add_argument("--cache-dir", default=str(CACHE))
    parser.add_argument("--reasoning", default=None, help="reasoning effort (default: judge.openrouter.REASONING_EFFORT)")
    args = parser.parse_args()

    rows = [json.loads(line) for line in open(DEV, encoding="utf-8")]
    if not args.all_dev:
        tuning = sorted((REPO / "splits" / "tuning_ids.txt").read_text(encoding="utf-8").split())
        sample = set(random.Random(SEED).sample(tuning, args.n))
        rows = [r for r in rows if r["id"] in sample]

    client_args = {k: v for k, v in (("model", args.model), ("reasoning_effort", args.reasoning)) if v}
    client = OpenRouterClient(**client_args)
    cache = Path(args.cache_dir)

    def run(row):
        trajectory = row["trajectory"]
        try:
            ask_model(trajectory, trajectory["case"], client=client, cache_dir=cache)
            return None
        except ModelUnavailable as e:
            return f"{row['id']}: {e}"

    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        failures = [f for f in pool.map(run, rows) if f]

    records, by_family = [], defaultdict(list)
    for row in rows:
        case = row["trajectory"]["case"]
        prompt_hash = hashlib.sha256(build_prompt(row["trajectory"], case).encode("utf-8")).hexdigest()
        path = cache / f"{case['case_id']}_{prompt_hash[:16]}.json"
        if path.exists():
            record = json.loads(path.read_text(encoding="utf-8"))
            records.append(record)
            by_family[row["family"]].append(record["reply"]["input_tokens"])

    n = len(records)
    total_in = sum(r["reply"]["input_tokens"] for r in records)
    total_out = sum(r["reply"]["output_tokens"] for r in records)
    costs = [r["reply"]["cost"] for r in records if r["reply"]["cost"] is not None]
    print(f"{n} of {len(rows)} trajectories answered, {len(failures)} failed")
    for f in failures:
        print("  FAILED", f)
    print(f"avg input {total_in / n:.0f} tokens | max input {max(r['reply']['input_tokens'] for r in records)}"
          f" | avg output {total_out / n:.0f} tokens | max output {max(r['reply']['output_tokens'] for r in records)}"
          f" | avg cost ${sum(costs) / max(len(costs), 1):.6f} | total cost ${sum(costs):.4f}")
    for family in sorted(by_family):
        tokens = by_family[family]
        print(f"  {family:22s} avg input {sum(tokens) / len(tokens):.0f}")


if __name__ == "__main__":
    main()
