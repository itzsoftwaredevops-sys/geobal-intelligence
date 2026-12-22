"""Pluggable LLM explanation adapter for AgroAdvisor (strictly post-filtered & optional)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

import httpx

from app.core.schemas import AdvisorLlmStatus


@dataclass(frozen=True)
class AdvisorLlmResponse:
    text: str | None
    status: AdvisorLlmStatus
    provider_name: str
    model_name: str | None = None
    detail: str | None = None


class AdvisorExplanationAdapter(Protocol):
    provider_name: str
    is_configured: bool

    def explain(
        self,
        *,
        grounded_facts: str,
        user_question: str,
        language_code: str,
        safety_rules: str,
    ) -> AdvisorLlmResponse: ...


class RuleGroundedOnlyAdapter:
    """Honest default adapter when no external LLM provider is configured."""

    provider_name: str = "rule_grounded_deterministic"
    is_configured: bool = False

    def explain(
        self,
        *,
        grounded_facts: str,
        user_question: str,
        language_code: str,
        safety_rules: str,
    ) -> AdvisorLlmResponse:
        _ = (grounded_facts, user_question, language_code, safety_rules)
        return AdvisorLlmResponse(
            text=None,
            status=AdvisorLlmStatus.NOT_CONFIGURED,
            provider_name=self.provider_name,
            model_name=None,
            detail="No external LLM provider configured; deterministic rule synthesis used.",
        )


class OpenAICompatibleExplanationAdapter:
    """Adapter for an OpenAI-compatible chat completions endpoint using de-identified facts.

    Never sends farmer PII or exact coordinates; output MUST pass deterministic safety
    guardrails before it can ever be surfaced to a user.
    """

    def __init__(
        self,
        *,
        api_url: str,
        api_key: str = "",
        model: str = "gpt-4o-mini",
        timeout_seconds: float = 8.0,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self._api_url = api_url.strip().rstrip("/")
        self._api_key = api_key.strip()
        self._model = model.strip() or "unspecified-model"
        self._timeout = timeout_seconds
        self._transport = transport
        self.provider_name = "openai_compatible_llm"
        self.is_configured = bool(self._api_url)

    def explain(
        self,
        *,
        grounded_facts: str,
        user_question: str,
        language_code: str,
        safety_rules: str,
    ) -> AdvisorLlmResponse:
        if not self.is_configured:
            return AdvisorLlmResponse(
                text=None,
                status=AdvisorLlmStatus.NOT_CONFIGURED,
                provider_name=self.provider_name,
                model_name=self._model,
                detail="LLM endpoint URL is not configured.",
            )

        endpoint = (
            self._api_url
            if self._api_url.endswith("/chat/completions")
            else f"{self._api_url}/chat/completions"
        )
        headers: dict[str, str] = {"Content-Type": "application/json"}
        if self._api_key:
            headers["Authorization"] = f"Bearer {self._api_key}"

        system_prompt = (
            "You are the explanation and translation layer for GEOBAL AgroAdvisor. "
            "ONLY explain the provided grounded facts and cited draft guidelines in "
            f"language code '{language_code}'. Do NOT invent pesticide dosages, spray rates, "
            "chemical mixing instructions, banned WHO Class Ia/Ib chemicals, or confirmed "
            "disease diagnoses. Always preserve uncertainty disclaimers.\n"
            f"Mandatory safety rules: {safety_rules}"
        )
        user_prompt = (
            f"De-identified grounded agronomic facts:\n{grounded_facts}\n\n"
            f"Farmer/officer question:\n{user_question}\n\n"
            "Write a clear, concise, practical response strictly grounded in the facts above."
        )
        body = {
            "model": self._model,
            "temperature": 0.1,
            "max_tokens": 450,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }

        try:
            with httpx.Client(timeout=self._timeout, transport=self._transport) as client:
                resp = client.post(endpoint, headers=headers, json=body)
            if resp.status_code >= 400:
                return AdvisorLlmResponse(
                    text=None,
                    status=AdvisorLlmStatus.FALLBACK_UNAVAILABLE,
                    provider_name=self.provider_name,
                    model_name=self._model,
                    detail=f"LLM provider returned HTTP {resp.status_code}.",
                )
            data = resp.json()
        except (httpx.HTTPError, ValueError) as exc:
            return AdvisorLlmResponse(
                text=None,
                status=AdvisorLlmStatus.FALLBACK_UNAVAILABLE,
                provider_name=self.provider_name,
                model_name=self._model,
                detail=f"LLM provider unavailable: {type(exc).__name__}.",
            )

        try:
            choices = data.get("choices")
            if not isinstance(choices, list) or not choices:
                raise ValueError("missing choices")
            first = choices[0]
            if not isinstance(first, dict):
                raise ValueError("invalid choice entry")
            msg = first.get("message")
            if not isinstance(msg, dict):
                raise ValueError("missing message")
            content = msg.get("content")
            if not isinstance(content, str) or not content.strip():
                raise ValueError("empty content")
            return AdvisorLlmResponse(
                text=content.strip(),
                status=AdvisorLlmStatus.USED_SAFETY_VERIFIED,
                provider_name=self.provider_name,
                model_name=str(data.get("model") or self._model),
                detail=None,
            )
        except (ValueError, TypeError):
            return AdvisorLlmResponse(
                text=None,
                status=AdvisorLlmStatus.FALLBACK_UNAVAILABLE,
                provider_name=self.provider_name,
                model_name=self._model,
                detail="LLM provider returned malformed response payload.",
            )