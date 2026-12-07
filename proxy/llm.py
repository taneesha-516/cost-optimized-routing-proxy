"""The only file that talks to the model provider (Groq or OpenAI).

Keeping the network call here means the rest of the code can be tested with a
fake client and never needs a real API key.
"""

import os
from dataclasses import dataclass

from openai import OpenAI, OpenAIError

from proxy.config import PROVIDER, PROVIDERS


@dataclass
class LLMResult:
    text: str
    tokens_in: int
    tokens_out: int
    complete: bool  # False if the answer was cut off by max_output_tokens


def make_client(provider: str = PROVIDER) -> OpenAI:
    """An OpenAI SDK client pointed at the chosen provider.

    Groq copies OpenAI's API, so the same SDK works: only the address and key change.
    """
    settings = PROVIDERS[provider]
    key = os.getenv(settings["api_key_env"])
    if not key:
        raise OpenAIError(f"{settings['api_key_env']} is not set. Put it in your .env file.")
    return OpenAI(api_key=key, base_url=settings["base_url"])


def call_model(model: str, prompt: str, max_output_tokens: int, client=None) -> LLMResult:
    """Send one prompt to one model and return the answer with real token counts."""
    client = client or make_client()
    response = client.responses.create(
        model=model,
        input=prompt,
        max_output_tokens=max_output_tokens,
    )
    return LLMResult(
        text=response.output_text,
        tokens_in=response.usage.input_tokens,
        tokens_out=response.usage.output_tokens,
        complete=response.status == "completed",
    )
