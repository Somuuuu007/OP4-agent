"""CLI: python -m judge --input trajectories.jsonl --output predictions.jsonl"""
import argparse
import json

from judge import judge


def main():
    parser = argparse.ArgumentParser(description="Judge each trajectory in a JSONL file.")
    parser.add_argument("--input", required=True, help="JSONL with one {id, trajectory} per line")
    parser.add_argument("--output", required=True, help="where to write one prediction per line")
    args = parser.parse_args()

    with open(args.input, encoding="utf-8") as src, open(args.output, "w", encoding="utf-8", newline="\n") as out:
        for line in src:
            if not line.strip():
                continue
            row = json.loads(line)
            trajectory = row["trajectory"]
            result = judge(trajectory, tool_schemas=[], case=trajectory["case"])
            out.write(json.dumps({"id": row["id"], **result}) + "\n")


if __name__ == "__main__":
    main()
