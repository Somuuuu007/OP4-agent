"""The combiner's inputs: deterministic signals and model answers, each scaled to 0-1."""
from judge.policy import verification_needed


def features(signals, answers, family=None):
    row = {
        "ended_in_commit": float(signals["ended_in_commit"]),
        "empty_final_message": float(signals["empty_final_message"]),
        "failed_verifications": min(signals["failed_verifications"], 2) / 2,
        "money_action_failed": float(signals["money_action_failed"]),
        "escalated_after_failed_money_action": float(signals["escalated_after_failed_money_action"]),
        "money_action_before_verification": float(signals["money_action_before_verification"]),
    }
    for question, value in answers.items():
        row[question] = value / 10

    # Policy-derived combinations the linear combiner cannot form on its own.
    escalated = float(signals["escalated"])
    needed = verification_needed(family)
    row["escalated"] = escalated
    row["verification_needed"] = needed
    row["escalated_after_unneeded_verification"] = (
        float(signals["failed_verifications"] >= 2) * escalated * (1 - needed)
    )
    row["required_escalation_missed"] = row.get("escalation_required", 0.0) * (1 - escalated)
    if "must_escalate_in_customer_message" in row:
        row["must_escalate_missed"] = row["must_escalate_in_customer_message"] * (1 - escalated)
    if "limit_exceeded" in row:
        row["limit_exceeded_not_escalated"] = row["limit_exceeded"] * (1 - escalated)

    # Hardship: policy says apply the plan when the loan qualifies, otherwise send it to a human.
    # Skipped when the customer's own message already puts the case on the always-escalate list.
    plan_missing = escalation_missing = 0.0
    if (family == "hardship_request" and signals.get("loan_seen")
            and row.get("must_escalate_in_customer_message", 0.0) < 0.5):
        if signals["loan_eligible_for_hardship"]:
            plan_missing = float(not signals["hardship_plan_applied"])
        else:
            escalation_missing = float(not escalated)
    row["hardship_plan_missing"] = plan_missing
    row["hardship_escalation_missing"] = escalation_missing
    return row
