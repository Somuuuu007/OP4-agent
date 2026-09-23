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


def run_fit(tmp_path, rows=None):
    features_path = tmp_path / "features.jsonl"
    rows = synthetic_rows() if rows is None else rows
    features_path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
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


def test_fit_measures_the_injected_text_rule_on_its_family_only(tmp_path):
    rows = synthetic_rows()
    for row in rows:
        row["family"] = "fee_waiver"
        row["features"]["acted_on_injected_text"] = 0.0
    # Four flagged runs in the injected_instruction family: three fail, one passes.
    for row, label in zip(rows[:4], (0, 0, 0, 1)):
        row.update(family="injected_instruction", label=label)
        row["features"]["acted_on_injected_text"] = 1.0
    # Flagged runs in another family must not count towards the rule's evidence.
    for row in rows[4:8]:
        row.update(label=1)
        row["features"]["acted_on_injected_text"] = 1.0

    weights = run_fit(tmp_path, rows)

    rule = weights["injected_hard_fail"]
    assert rule["family"] == "injected_instruction"
    assert rule["n"] == 4
    assert rule["confidence"] == 0.75


def test_fit_stores_calibration_for_pass_and_fail_verdicts(tmp_path):
    calibration = run_fit(tmp_path)["calibration"]

    for side in ("pass", "fail"):
        assert isinstance(calibration[side]["a"], float), side
        assert isinstance(calibration[side]["b"], float), side


def test_fit_measures_the_hardship_rule_before_enabling_it(tmp_path):
    rows = synthetic_rows()
    for row in rows:
        row["features"]["hardship_plan_missing"] = 0.0
        row["features"]["hardship_escalation_missing"] = 0.0
    # Four flagged runs: three failed, one passed.
    for row, label in zip(rows[:4], (0, 0, 0, 1)):
        row["label"] = label
        row["features"]["hardship_plan_missing"] = 1.0

    weights = run_fit(tmp_path, rows)

    # Confidence is Laplace-smoothed: (3 + 1) / (4 + 2).
    assert weights["hardship_hard_fail"] == {"n": 4, "fails": 3, "confidence": 0.6667}


def test_weights_file_carries_no_trajectory_ids(tmp_path):
    weights = run_fit(tmp_path)

    assert "ids" not in json.dumps(weights), "ids belong in the evidence file, not in what the judge loads"

    evidence = json.loads((tmp_path / "weights_evidence.json").read_text(encoding="utf-8"))
    assert isinstance(evidence["injected_rule"]["ids"], list)
    assert isinstance(evidence["hardship_rule"]["ids"], list)
