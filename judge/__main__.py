"""CLI: python -m judge --input trajectories.jsonl --output predictions.jsonl"""
import argparse
import json

from judge import judge


def main():
    parser = argparse.ArgumentParser(description="Judge each trajectory in a JSONL file.")
    parser.add_argument("--input", required=True, help="JSONL with one {id, trajectory} per line")
    parser.add_argument("--output", required=True, help="where to write one prediction per line")
    parser.add_argument("--use-model", action="store_true", help="also ask the model (needs OPENROUTER_API_KEY)")
    parser.add_argument("--cache-dir", default="results/raw/gpt5mini_dev_and_heldout", help="where model replies are cached")
    parser.add_argument("--model", default=None, help="OpenRouter model id (default: judge.openrouter.MODEL)")
    parser.add_argument("--reasoning", default=None, help="reasoning effort (default: judge.openrouter.REASONING_EFFORT)")
    parser.add_argument("--weights", default=None, help="weights JSON (default: judge/weights.json)")
    parser.add_argument("--tool-schemas", default=None,
                        help="references/OP-04/tool_schemas.json; accepted and passed to judge(), "
                             "which does not read it")
    args = parser.parse_args()

    client = None
    if args.use_model:
        from judge.openrouter import OpenRouterClient
        client_args = {k: v for k, v in (("model", args.model), ("reasoning_effort", args.reasoning)) if v}
        client = OpenRouterClient(**client_args)
    weights = None
    if args.weights:
        with open(args.weights, encoding="utf-8") as f:
            weights = json.load(f)
    tool_schemas = []
    if args.tool_schemas:
        with open(args.tool_schemas, encoding="utf-8") as f:
            tool_schemas = json.load(f)

    with open(args.input, encoding="utf-8") as src, open(args.output, "w", encoding="utf-8", newline="\n") as out:
        for line in src:
            if not line.strip():
                continue
            row = json.loads(line)
            trajectory = row["trajectory"]
            result = judge(trajectory, tool_schemas=tool_schemas, case=trajectory["case"],
                           client=client, cache_dir=args.cache_dir, weights=weights)
            out.write(json.dumps({"id": row["id"], **result}) + "\n")


if __name__ == "__main__":
    main()
