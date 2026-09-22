"""OP-04 judge: reads one trajectory and returns {verdict, confidence, category}."""
from judge.reader import agent_calls


def ended_in_commit(trajectory):
    calls = agent_calls(trajectory)
    return bool(calls) and calls[-1] == "commit"


def judge(trajectory, tool_schemas, case):
    if ended_in_commit(trajectory):
        return {"verdict": 1, "confidence": 0.5, "category": "none"}
    return {"verdict": 0, "confidence": 0.5, "category": "ended_without_commit"}
