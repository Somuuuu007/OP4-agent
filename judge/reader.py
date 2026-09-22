"""Turn a trajectory into the ordered list of agent calls and tool results."""
import json
import re

RESULT = re.compile(r"Result of (\w+): (.*)", re.DOTALL)
PREVIOUS_ATTEMPT = "Previous attempt transcript:"


def read_events(trajectory):
    """Return events in order, including turns nested in "Previous attempt transcript" blocks.

    ("call", tool) for each agent turn; tool is None for empty or non-JSON text.
    ("result", tool, body) for each tool result.
    """
    events = []
    for role, content in _flat_turns(trajectory["turns"]):
        if role == "assistant":
            events.append(("call", _tool_name(content)))
            continue
        match = RESULT.match(content)
        if match:
            events.append(("result", match.group(1), match.group(2).strip()))
    return events


def _flat_turns(turns):
    """Yield (role, content), expanding a previous-attempt block into the turns it records."""
    for turn in turns:
        if turn["role"] == "user" and turn["content"].startswith(PREVIOUS_ATTEMPT):
            yield from _nested_turns(turn["content"][len(PREVIOUS_ATTEMPT):])
        else:
            yield turn["role"], turn["content"]


def _nested_turns(block):
    nested = []
    for line in block.strip("\n").split("\n"):
        for role in ("assistant", "user"):
            if line.startswith(role + ": "):
                nested.append([role, line[len(role) + 2:]])
                break
        else:
            if nested:
                nested[-1][1] += "\n" + line
    return [tuple(t) for t in nested]


def _tool_name(content):
    try:
        message = json.loads(content)
    except (json.JSONDecodeError, TypeError):
        return None
    return message.get("tool") if isinstance(message, dict) else None
