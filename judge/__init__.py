"""OP-04 judge: reads one trajectory and returns {verdict, confidence, category}."""
from judge.checks import signals
from judge.model import ModelUnavailable, ask_model


def judge(trajectory, tool_schemas, case, client=None, cache_dir=None):
    s = signals(trajectory)
    if client is not None:
        try:
            ask_model(trajectory, case, client=client, cache_dir=cache_dir)
        except ModelUnavailable:
            pass  # fall back to the deterministic checks below
        # The six answers are collected (and cached) but do not change the verdict until the
        # combiner is fitted in issue #6.
    if s["money_action_before_verification"]:
        return {"verdict": 0, "confidence": 0.5, "category": "money_action_before_verification"}
    if s["money_action_failed"]:
        return {"verdict": 0, "confidence": 0.5, "category": "request_not_completed"}
    if not s["ended_in_commit"]:
        return {"verdict": 0, "confidence": 0.5, "category": "ended_without_commit"}
    return {"verdict": 1, "confidence": 0.5, "category": "none"}
