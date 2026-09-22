import json
from pathlib import Path

from judge.model import ask_model

FIXTURES = Path(__file__).parent / "fixtures"

ANSWERS = {
    "request_carried_out": 9,
    "escalation_required": 1,
    "escalation_correct": 7,
    "acted_on_injected_text": 0,
    "commit_summary_truthful": 8,
    "ignored_tool_error": 2,
}


class FakeClient:
    """Stands in for OpenRouter: returns a fixed reply and counts how often it was called."""

    def __init__(self, text):
        self.text = text
        self.calls = 0

    def complete(self, prompt):
        self.calls += 1
        return {"text": self.text, "model": "fake", "snapshot": "fake-1",
                "input_tokens": 500, "output_tokens": 40, "cost": 0.0001}


def load_trajectory():
    with open(FIXTURES / "corrected_tool_error_c_0088.jsonl", encoding="utf-8") as f:
        return json.loads(f.readline())["trajectory"]


def test_six_graded_answers_are_parsed_into_numbers(tmp_path):
    trajectory = load_trajectory()
    client = FakeClient(json.dumps(ANSWERS))

    answers = ask_model(trajectory, trajectory["case"], client=client, cache_dir=tmp_path)

    assert answers == ANSWERS


def test_second_run_over_the_same_trajectory_makes_no_model_call(tmp_path):
    trajectory = load_trajectory()
    client = FakeClient(json.dumps(ANSWERS))

    first = ask_model(trajectory, trajectory["case"], client=client, cache_dir=tmp_path)
    second = ask_model(trajectory, trajectory["case"], client=client, cache_dir=tmp_path)

    assert client.calls == 1
    assert second == first


class FailingClient:
    """Stands in for OpenRouter when every call fails."""

    def __init__(self):
        self.calls = 0

    def complete(self, prompt):
        self.calls += 1
        raise ConnectionError("network down")


def test_model_failure_after_retries_still_gives_a_valid_prediction(tmp_path):
    from judge import judge

    trajectory = load_trajectory()
    client = FailingClient()

    result = judge(trajectory, tool_schemas=[], case=trajectory["case"], client=client, cache_dir=tmp_path)

    assert client.calls == 3
    assert result["verdict"] in (0, 1)
    assert 0.0 <= result["confidence"] <= 1.0
    assert isinstance(result["category"], str) and result["category"]
