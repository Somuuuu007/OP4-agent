import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).parent.parent


def synthetic_rows():
    """A small labelled set: runs that do not commit, or move money before verifying, fail."""
    rows = []
    for i in range(60):
        case_id = f"c_{i // 3:03d}"
        ended_in_commit = 0 if i % 5 == 0 else 1
        money_before_verify = 1 if i % 7 == 0 else 0
        request_done = 1.0 if i % 4 else 0.3
        label = int(ended_in_commit and not money_before_verify and request_done > 0.5)
        rows.append({
            "id": f"m::{case_id}#r{i % 3}",
            "case_id": case_id,
            "label": label,
            "features": {
                "ended_in_commit": ended_in_commit,
                "money_action_before_verification": money_before_verify,
                "request_carried_out": request_done,
            },
        })
    return rows


def run_fit(tmp_path):
    features_path = tmp_path / "features.jsonl"
    features_path.write_text("".join(json.dumps(r) + "\n" for r in synthetic_rows()), encoding="utf-8")
    weights_path = tmp_path / "weights.json"
    subprocess.run(
        [sys.executable, "-m", "judge.fit", "--input", str(features_path), "--output", str(weights_path)],
        check=True, cwd=REPO,
    )
    return json.loads(weights_path.read_text(encoding="utf-8"))


def test_fit_writes_a_readable_weights_file(tmp_path):
    weights = run_fit(tmp_path)

    assert set(weights["weights"]) == {"ended_in_commit", "money_action_before_verification", "request_carried_out"}
    assert all(isinstance(w, float) for w in weights["weights"].values())
    assert isinstance(weights["bias"], float)
    assert 0.0 < weights["threshold"] < 1.0


def test_signals_with_an_obvious_direction_point_towards_fail(tmp_path):
    weights = run_fit(tmp_path)["weights"]

    assert weights["ended_in_commit"] > 0, "not committing should push towards fail"
    assert weights["money_action_before_verification"] < 0, "money before verification should push towards fail"
