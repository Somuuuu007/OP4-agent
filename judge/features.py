"""The combiner's inputs: deterministic signals and model answers, each scaled to 0-1."""


def features(signals, answers):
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
    return row
