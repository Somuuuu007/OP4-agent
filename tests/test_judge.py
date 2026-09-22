import json
import subprocess
import sys
from pathlib import Path

from judge import judge

FIXTURES = Path(__file__).parent / "fixtures"


def load_rows(name):
    with open(FIXTURES / name, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def test_trajectory_that_never_commits_is_not_predicted_pass():
    for row in load_rows("c_0088_gpt5mini.jsonl"):
        trajectory = row["trajectory"]
        result = judge(trajectory, tool_schemas=[], case=trajectory["case"])
        assert result["verdict"] == 0, row["id"]
        assert result["category"] == "ended_without_commit", row["id"]
        assert 0.0 <= result["confidence"] <= 1.0, row["id"]


def test_cli_writes_one_well_formed_prediction_per_input_id(tmp_path):
    input_path = FIXTURES / "c_0088_gpt5mini.jsonl"
    output_path = tmp_path / "predictions.jsonl"

    subprocess.run(
        [sys.executable, "-m", "judge", "--input", str(input_path), "--output", str(output_path)],
        check=True,
        cwd=Path(__file__).parent.parent,
    )

    input_ids = [row["id"] for row in load_rows("c_0088_gpt5mini.jsonl")]
    lines = output_path.read_text(encoding="utf-8").splitlines()
    predictions = [json.loads(line) for line in lines]
    assert [p["id"] for p in predictions] == input_ids
    for p in predictions:
        assert set(p) == {"id", "verdict", "confidence", "category"}
        assert p["verdict"] in (0, 1)
        assert 0.0 <= p["confidence"] <= 1.0
        assert isinstance(p["category"], str) and p["category"]
