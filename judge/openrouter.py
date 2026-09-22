"""The real model client: one chat completion through OpenRouter.

The API key is read from the OPENROUTER_API_KEY environment variable (or a local .env file) and is
never written anywhere.
"""
import os
from pathlib import Path

MODEL = "openai/gpt-5-mini"
BASE_URL = "https://openrouter.ai/api/v1"
TIMEOUT_SECONDS = 60
MAX_OUTPUT_TOKENS = 500  # the output budget per trajectory
REASONING_EFFORT = "minimal"


class OpenRouterClient:
    def __init__(self, model=MODEL, reasoning_effort=REASONING_EFFORT):
        from openai import OpenAI

        key = os.environ.get("OPENROUTER_API_KEY") or _key_from_dotenv()
        if not key:
            raise RuntimeError("OPENROUTER_API_KEY is not set (environment or .env)")
        self.model = model
        self.reasoning_effort = reasoning_effort
        # Retries are done by judge.model so every attempt is counted the same way.
        self._client = OpenAI(api_key=key, base_url=BASE_URL, timeout=TIMEOUT_SECONDS, max_retries=0)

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
