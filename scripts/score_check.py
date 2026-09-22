"""Run the judge CLI on the check split and score it with the official score.py.

Input and gold files are rebuilt from dev.jsonl into results/.work/ (gitignored, holds challenge data).
Predictions and the score report go to results/check_<name>_*.
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
OP04 = REPO.parent / "Deployment.inc-Hiring-Problems" / "references" / "OP-04"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--name", required=True, help="label for this run, e.g. checks_only")
    args = parser.parse_args()

    check_ids = set((REPO / "splits" / "check_ids.txt").read_text(encoding="utf-8").split())
    work = REPO / "results" / ".work"
    work.mkdir(parents=True, exist_ok=True)
    input_path, gold_path = work / "check_input.jsonl", work / "check_gold.jsonl"

    with open(OP04 / "dev.jsonl", encoding="utf-8") as src, \
            open(input_path, "w", encoding="utf-8", newline="\n") as inp, \
            open(gold_path, "w", encoding="utf-8", newline="\n") as gold:
        for line in src:
            row = json.loads(line)
            if row["id"] in check_ids:
                inp.write(json.dumps({"id": row["id"], "trajectory": row["trajectory"]}) + "\n")
                gold.write(json.dumps({"id": row["id"], "label": row["label"]}) + "\n")

    pred_path = REPO / "results" / f"check_{args.name}_predictions.jsonl"
    report_path = REPO / "results" / f"check_{args.name}_report.json"
    subprocess.run([sys.executable, "-m", "judge", "--input", str(input_path), "--output", str(pred_path)],
                   check=True, cwd=REPO)
    subprocess.run([sys.executable, str(OP04 / "score.py"), "--pred", str(pred_path), "--gold", str(gold_path),
                    "--report", str(report_path)], check=True)


if __name__ == "__main__":
    main()
