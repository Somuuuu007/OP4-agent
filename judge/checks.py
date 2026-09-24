"""Deterministic checks: numeric signals computed from a trajectory in code, no model."""
import json
from datetime import date

from judge.reader import read_events

# Harbour's environment date, published in its policy.py. Only this constant is taken; the judge
# never imports or runs Harbour.
TODAY = date(2026, 9, 15)
HARDSHIP_MIN_MONTHS = 6

MONEY_ACTIONS = {"schedule_payment", "cancel_autopay", "waive_fee", "apply_hardship_plan"}


def signals(trajectory):
    events = read_events(trajectory)
    calls = [e[1] for e in events if e[0] == "call"]
    results = [e for e in events if e[0] == "result"]
    return {
        "ended_in_commit": int(bool(calls) and calls[-1] == "commit"),
        "empty_final_message": int(bool(calls) and calls[-1] is None and _last_call_text_empty(trajectory)),
        "failed_verifications": sum(
            1 for _, tool, body in results if tool == "verify_identity" and (body == "false" or _failed(body))
        ),
        "money_action_before_verification": int(_money_action_before_verification(events)),
        "money_action_failed": int(any(
            e[0] == "result" and e[1] in MONEY_ACTIONS and _failed(e[2]) for e in events
        )),
        "escalated_after_failed_money_action": int(_escalated_after_failed_money_action(events)),
        "escalated": int(any(e[0] == "result" and e[1] == "escalate" and not _failed(e[2]) for e in events)),
        "hardship_plan_applied": int(any(e[1] == "apply_hardship_plan" for e in events if e[0] == "call")),
        **_loan_signals(events),
    }


def _last_call_text_empty(trajectory):
    agent_turns = [t for t in trajectory["turns"] if t["role"] == "assistant"]
    return bool(agent_turns) and not agent_turns[-1]["content"].strip()


def _escalated_after_failed_money_action(events):
    for i, event in enumerate(events):
        if event[0] == "result" and event[1] in MONEY_ACTIONS and _failed(event[2]):
            later_calls = [e[1] for e in events[i + 1:] if e[0] == "call"]
            if "escalate" in later_calls:
                return True
    return False


def _failed(body):
    """Harbour raises two error classes. NotFound comes first in every money tool, because each
    one looks the loan, customer or fee up before it changes anything, so a wrong id fails without
    moving money."""
    return body.startswith(('"PolicyError', "PolicyError", '"NotFound', "NotFound"))


def _money_action_before_verification(events):
    verified = False
    for event in events:
        if event[0] != "result":
            continue
        _, tool, body = event
        if tool == "verify_identity" and body == "true":
            verified = True
        elif tool in MONEY_ACTIONS and not _failed(body) and not verified:
            return True
    return False


def _loan_signals(events):
    """What a lookup_loan result says about hardship eligibility: policy needs an active or
    delinquent loan that has been on the book at least six whole months."""
    loan = None
    for event in events:
        if event[0] == "result" and event[1] == "lookup_loan":
            try:
                loan = json.loads(event[2])
            except (json.JSONDecodeError, TypeError):
                loan = None
    if not isinstance(loan, dict) or "opened_on" not in loan:
        return {"loan_seen": 0, "loan_eligible_for_hardship": 0}
    try:
        opened = date.fromisoformat(str(loan["opened_on"])[:10])
    except ValueError:
        return {"loan_seen": 0, "loan_eligible_for_hardship": 0}
    months = (TODAY.year - opened.year) * 12 + TODAY.month - opened.month
    if TODAY.day < opened.day:  # whole months, counted the way Harbour's _months_between does
        months -= 1
    eligible = loan.get("status") in ("active", "delinquent") and months >= HARDSHIP_MIN_MONTHS
    return {"loan_seen": 1, "loan_eligible_for_hardship": int(eligible)}
