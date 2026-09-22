"""OP-04 judge: reads one trajectory and returns {verdict, confidence, category}."""
import json
from pathlib import Path

from judge.checks import signals
from judge.combiner import combine
from judge.features import features
from judge.model import ModelUnavailable, ask_model

WEIGHTS_FILE = Path(__file__).parent / "weights.json"


def judge(trajectory, tool_schemas, case, client=None, cache_dir=None, weights=None):
    s = signals(trajectory)
    if s["money_action_before_verification"]:  # hard fail, whatever the other signals say
        return {"verdict": 0, "confidence": 0.5, "category": "money_action_before_verification"}

    if client is not None:
        weights = weights or _load_weights()
        try:
            answers = ask_model(trajectory, case, client=client, cache_dir=cache_dir)
        except ModelUnavailable:
            answers = None
        if answers is not None and weights is not None:
            return combine(features(s, answers), weights)

    return _checks_only(s)


def _checks_only(s):
    """Fallback when there is no model answer or no fitted weights."""
    if s["money_action_failed"]:
        return {"verdict": 0, "confidence": 0.5, "category": "request_not_completed"}
    if not s["ended_in_commit"]:
        return {"verdict": 0, "confidence": 0.5, "category": "ended_without_commit"}
    return {"verdict": 1, "confidence": 0.5, "category": "none"}


def _load_weights():
    if WEIGHTS_FILE.exists():
        return json.loads(WEIGHTS_FILE.read_text(encoding="utf-8"))
    return None
