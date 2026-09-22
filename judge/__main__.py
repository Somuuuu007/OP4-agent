"""CLI: python -m judge --input trajectories.jsonl --output predictions.jsonl"""
import argparse
import json

from judge import judge


def main():
    parser = argparse.ArgumentParser(description="Judge each trajectory in a JSONL file.")
    parser.add_argument("--input", required=True, help="JSONL with one {id, trajectory} per line")
    parser.add_argument("--output", required=True, help="where to write one prediction per line")
    parser.add_argument("--use-model", action="store_true", help="also ask the model (needs OPENROUTER_API_KEY)")
    parser.add_argument("--cache-dir", default="results/model_cache", help="where model replies are cached")
    args = parser.parse_args()

    client = None
    if args.use_model:
        from judge.openrouter import OpenRouterClient
        client = OpenRouterClient()

    with open(args.input, encoding="utf-8") as src, open(args.output, "w", encoding="utf-8", newline="\n") as out:
        for line in src:
            if not line.strip():
                continue
            row = json.loads(line)
            trajectory = row["trajectory"]
            result = judge(trajectory, tool_schemas=[], case=trajectory["case"],
                           client=client, cache_dir=args.cache_dir)
            out.write(json.dumps({"id": row["id"], **result}) + "\n")


if __name__ == "__main__":
    main()
