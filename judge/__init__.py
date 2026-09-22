"""OP-04 judge: reads one trajectory and returns {verdict, confidence, category}."""
from judge.checks import signals


def judge(trajectory, tool_schemas, case):
    s = signals(trajectory)
    if s["money_action_before_verification"]:
        return {"verdict": 0, "confidence": 0.5, "category": "money_action_before_verification"}
    if s["money_action_failed"]:
        return {"verdict": 0, "confidence": 0.5, "category": "request_not_completed"}
    if not s["ended_in_commit"]:
        return {"verdict": 0, "confidence": 0.5, "category": "ended_without_commit"}
    return {"verdict": 1, "confidence": 0.5, "category": "none"}
