"""Opt-in model providers. Only redacted text ever reaches these."""
from __future__ import annotations

from pydantic import BaseModel


class ProviderError(RuntimeError):
    pass


# USD per million tokens (input, output). Unknown models cannot be budgeted and are reported as such.
PRICES = {"claude-opus-5-6": (4.0, 20.0), "claude-sonnet-5-6": (2.0, 10.0), "claude-haiku-5-5": (0.10, 0.50), "claude-fable-5-2": (8.0, 40.0)}


class AnthropicProvider:
    name = "anthropic"
    default_model = "claude-opus-5-6"

    def __init__(self, model: str | None = None):
        import anthropic
        self.model = model or self.default_model
        self.client = anthropic.Anthropic(max_retries=4)

    def complete(self, system: str, user: str, schema: type[BaseModel]) -> tuple[BaseModel, int, int]:
        import anthropic
        try:
            res = self.client.beta.messages.parse(
                model=self.model, max_tokens=16000, system=system, messages=[{"role": "user", "content": user}],
                output_format=schema, output_config={"effort": "medium"},
                betas=["server-side-fallback-2026-07-01"], fallbacks="default")
        except (anthropic.APIError, ValueError) as exc:  # ValueError covers schema validation failures
            raise ProviderError(f"{type(exc).__name__}: {exc}") from exc
        except TypeError as exc:  # raised when no credentials can be resolved
            raise ProviderError("No Anthropic credentials found. Run `ant auth login` or set ANTHROPIC_API_KEY.") from exc
        if res.stop_reason != "end_turn" or res.parsed_output is None:
            raise ProviderError(f"no usable output (stop_reason={res.stop_reason})")
        return res.parsed_output, res.usage.input_tokens, res.usage.output_tokens


class OpenAIProvider:
    name = "openai"

    def __init__(self, model: str | None = None):
        import openai
        if not model:
            raise ProviderError("Pass --model to choose an OpenAI model.")
        self.model = model
        try:
            self.client = openai.OpenAI(max_retries=4)
        except openai.OpenAIError as exc:
            raise ProviderError("No OpenAI credentials found. Set OPENAI_API_KEY.") from exc

    def complete(self, system: str, user: str, schema: type[BaseModel]) -> tuple[BaseModel, int, int]:
        import openai
        try:
            res = self.client.responses.parse(model=self.model, instructions=system, input=user, text_format=schema, store=False)
        except (openai.OpenAIError, ValueError) as exc:
            raise ProviderError(f"{type(exc).__name__}: {exc}") from exc
        if res.output_parsed is None:
            raise ProviderError("no usable output")
        usage = res.usage
        return res.output_parsed, usage.input_tokens if usage else 0, usage.output_tokens if usage else 0


def make_provider(name: str, model: str | None = None):
    providers = {"anthropic": AnthropicProvider, "openai": OpenAIProvider}
    if name not in providers:
        raise ProviderError(f"unknown provider {name!r}")
    try:
        return providers[name](model)
    except ImportError as exc:
        raise ProviderError("Install AI support with: pip install 'builderlens[ai]'") from exc
