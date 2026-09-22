"""Turn a trajectory into the list of calls the agent made."""
import json


def agent_calls(trajectory):
    """Return one entry per agent turn: the tool name, or None for empty or non-JSON text."""
    calls = []
    for turn in trajectory["turns"]:
        if turn["role"] != "assistant":
            continue
        try:
            message = json.loads(turn["content"])
        except (json.JSONDecodeError, TypeError):
            calls.append(None)
            continue
        calls.append(message.get("tool") if isinstance(message, dict) else None)
    return calls
