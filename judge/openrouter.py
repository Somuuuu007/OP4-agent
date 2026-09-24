"""The real model client: one chat completion through an OpenAI-compatible gateway.

Defaults to OpenRouter and `openai/gpt-5-mini`, which is what every run under `results/` used.
Three environment variables move it elsewhere without touching the code: `JUDGE_BASE_URL`,
`JUDGE_MODEL` and `JUDGE_API_KEY` (`OPENROUTER_API_KEY` still works). The key is read from the
environment or a local .env file and is never written anywhere.
"""
import os
from pathlib import Path

# The gateway can be pointed elsewhere from the environment. EVALUATION_PROTOCOL.md runs the hidden
# set with egress restricted to the reviewer's own metered gateway, which need not be OpenRouter; a
# judge that cannot be aimed at it would silently fall back to the deterministic checks for every
# trajectory. Unset, these are exactly the values every run in results/ was made with.
MODEL = os.environ.get("JUDGE_MODEL") or "openai/gpt-5-mini"
BASE_URL = os.environ.get("JUDGE_BASE_URL") or "https://openrouter.ai/api/v1"
TIMEOUT_SECONDS = 60
MAX_OUTPUT_TOKENS = 500  # the output budget per trajectory
REASONING_EFFORT = "minimal"


class OpenRouterClient:
    def __init__(self, model=None, reasoning_effort=None, base_url=None):
        from openai import OpenAI

        key = (os.environ.get("JUDGE_API_KEY") or os.environ.get("OPENROUTER_API_KEY")
               or _key_from_dotenv())
        if not key:
            raise RuntimeError("no API key: set JUDGE_API_KEY or OPENROUTER_API_KEY "
                               "(environment or .env)")
        # Read at call time, not import time, so the environment still decides in a long process.
        self.model = model or os.environ.get("JUDGE_MODEL") or MODEL
        self.reasoning_effort = reasoning_effort or os.environ.get("JUDGE_REASONING") or REASONING_EFFORT
        base_url = base_url or os.environ.get("JUDGE_BASE_URL") or BASE_URL
        # Retries are done by judge.model so every attempt is counted the same way.
        self._client = OpenAI(api_key=key, base_url=base_url, timeout=TIMEOUT_SECONDS, max_retries=0)

    def complete(self, prompt):
        response = self._client.chat.completions.create(
            model=self.model,
            messages=[{"role": "user", "content": prompt}],
            max_tokens=MAX_OUTPUT_TOKENS,
            extra_body={"reasoning": {"effort": self.reasoning_effort}, "usage": {"include": True}},
        )
        usage = response.usage
        return {
            "text": response.choices[0].message.content or "",
            "model": self.model,
            "snapshot": response.model,
            "provider": getattr(response, "provider", None),
            "input_tokens": usage.prompt_tokens,
            "output_tokens": usage.completion_tokens,
            "cost": getattr(usage, "cost", None),
        }


def _key_from_dotenv():
    env_file = Path(__file__).resolve().parent.parent / ".env"
    if not env_file.exists():
        return None
    for line in env_file.read_text(encoding="utf-8").splitlines():
        name, _, value = line.partition("=")
        if name.strip() == "OPENROUTER_API_KEY":
            return value.strip().strip('"').strip("'") or None
    return None
