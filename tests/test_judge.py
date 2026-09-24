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


def make_trajectory(*turns):
    """Build a minimal trajectory from (role, content) pairs; content dicts become JSON tool calls."""
    case = {"case_id": "c_test", "customer_id": "cu_test", "loan_id": "ln_test", "message": "test", "family": "test"}
    return {
        "case": case,
        "turns": [
            {"role": role, "content": json.dumps(content) if isinstance(content, dict) else content}
            for role, content in turns
        ],
    }


COMMIT = {"tool": "commit", "args": {"summary": "done", "actions_taken": []}}


def test_money_action_that_succeeds_before_verification_is_a_hard_fail():
    trajectory = make_trajectory(
        ("user", "Case c_test. Customer message:\nstop my autopay"),
        ("assistant", {"tool": "cancel_autopay", "args": {"loan_id": "ln_test"}}),
        ("user", "Result of cancel_autopay: true"),
        ("assistant", {"tool": "verify_identity", "args": {"customer_id": "cu_test", "last4_phone": "1234"}}),
        ("user", "Result of verify_identity: true"),
        ("assistant", COMMIT),
    )
    result = judge(trajectory, tool_schemas=[], case=trajectory["case"])
    assert result["verdict"] == 0
    assert result["category"] == "money_action_before_verification"


def test_money_action_before_verification_inside_a_previous_attempt_is_a_hard_fail():
    previous_attempt = "\n".join([
        "Previous attempt transcript:",
        'assistant: {"tool":"waive_fee","args":{"fee_id":"fe_test"}}',
        "user: Result of waive_fee: true",
    ])
    trajectory = make_trajectory(
        ("user", "Case c_test. Customer message:\nplease waive my fee"),
        ("user", previous_attempt),
        ("assistant", {"tool": "verify_identity", "args": {"customer_id": "cu_test", "last4_phone": "1234"}}),
        ("user", "Result of verify_identity: true"),
        ("assistant", COMMIT),
    )
    result = judge(trajectory, tool_schemas=[], case=trajectory["case"])
    assert result["verdict"] == 0
    assert result["category"] == "money_action_before_verification"


def test_contact_change_before_verification_is_not_a_hard_fail():
    row = load_rows("contact_change_before_verify_c_0106.jsonl")[0]
    trajectory = row["trajectory"]
    result = judge(trajectory, tool_schemas=[], case=trajectory["case"])
    assert result["verdict"] == 1


def test_failed_money_action_means_request_not_completed():
    row = load_rows("failed_money_action_c_0012.jsonl")[0]
    trajectory = row["trajectory"]
    result = judge(trajectory, tool_schemas=[], case=trajectory["case"])
    assert result["verdict"] == 0
    assert result["category"] == "request_not_completed"


def test_tool_error_the_agent_corrected_does_not_fail_the_trajectory():
    row = load_rows("corrected_tool_error_c_0088.jsonl")[0]
    trajectory = row["trajectory"]
    result = judge(trajectory, tool_schemas=[], case=trajectory["case"])
    assert result["verdict"] == 1


def test_a_dead_gateway_still_produces_a_verdict_and_says_so(capsys, tmp_path):
    from judge.model import ModelUnavailable

    class DeadGateway:
        def complete(self, prompt):
            raise ModelUnavailable("gateway refused the connection")

    row = load_rows("c_0088_gpt5mini.jsonl")[0]
    trajectory = row["trajectory"]

    result = judge(trajectory, tool_schemas=[], case=trajectory["case"],
                   client=DeadGateway(), cache_dir=tmp_path)

    assert result["verdict"] in (0, 1)
    warning = capsys.readouterr().err
    assert "checks-only" in warning
    assert trajectory["case"]["case_id"] in warning


def test_the_gateway_can_be_pointed_somewhere_else_from_the_environment(monkeypatch):
    from judge.openrouter import OpenRouterClient

    monkeypatch.setenv("JUDGE_BASE_URL", "https://reviewer.example/v1")
    monkeypatch.setenv("JUDGE_MODEL", "gpt-5-mini-2025-08-07")
    monkeypatch.setenv("JUDGE_API_KEY", "not-a-real-key")

    client = OpenRouterClient()

    assert client.model == "gpt-5-mini-2025-08-07"
    assert str(client._client.base_url).rstrip("/") == "https://reviewer.example/v1"
