"""Async HTTP client for Google's Generative Language API (Gemini / Gemma).

Availability & reliability guarantees:
- Primary model defaults to `gemini-3.1-flash-lite`; optional fallback model
  defaults to `gemma-4-26b-a4b-it`.
- Transient HTTP 503 / 429, connection errors, and timeouts retry with bounded
  exponential backoff and jitter, then fall back to the secondary model.
- Enforces a strict overall request deadline across all attempts and sleeps.
- Permanent 4xx errors (400, 401, 403, 404, 422, etc. — anything except 429)
  fail immediately with NO retry and NO fallback.
- Sends the API key strictly in the `x-goog-api-key` header (never in query URLs).
- Never logs, returns, or embeds the API key, headers, or user description.
- Explicitly ignores `thought: true` reasoning parts returned by Gemma 4 models.
"""

import asyncio
from dataclasses import dataclass
import logging
import random
import re
import time
from typing import Any, Awaitable, Callable, Optional
import httpx

from app.core.config import settings

logger = logging.getLogger("packo.gemma_client")

_GOOGLE_KEY_RE = re.compile(r"AIza[0-9A-Za-z_\-]{16,}")
_BEARER_RE = re.compile(r"Bearer\s+[A-Za-z0-9\-._~+/]+=*", re.IGNORECASE)
_MIN_ATTEMPT_BUDGET_SECONDS = 0.5
_RETRYABLE_STATUS_CODES = frozenset({429, 503})


@dataclass(frozen=True)
class GemmaGenerationResult:
    text: str
    model_used: str
    fallback_used: bool
    attempts: int
    latency_ms: int
    thought_parts_ignored: int


def _sanitize_error_text(text: str, api_key: str) -> str:
    cleaned = text
    secret = (api_key or "").strip()
    if secret:
        cleaned = cleaned.replace(secret, "[REDACTED]")
    cleaned = _GOOGLE_KEY_RE.sub("[REDACTED_KEY]", cleaned)
    cleaned = _BEARER_RE.sub("Bearer [REDACTED]", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned[:300]


def extract_safe_upstream_error(resp: httpx.Response, api_key: str) -> tuple[Optional[str], Optional[str]]:
    """Safely extract Google API error status and message without leaking secrets or user data."""
    upstream_status: Optional[str] = None
    upstream_message: Optional[str] = None
    try:
        body = resp.json()
    except ValueError:
        return None, None
    if isinstance(body, dict):
        err = body.get("error")
        if isinstance(err, dict):
            raw_status = err.get("status")
            raw_msg = err.get("message")
            if isinstance(raw_status, str):
                upstream_status = _sanitize_error_text(raw_status, api_key)[:64]
            if isinstance(raw_msg, str):
                upstream_message = _sanitize_error_text(raw_msg, api_key)
    return upstream_status, upstream_message


class GemmaError(Exception):
    """Base error for Gemma API failures."""

    def __init__(self, message: str, status_code: int = 502, code: str = "ASSISTANT_ERROR"):
        self.message = message
        self.status_code = status_code
        self.code = code
        super().__init__(message)


class GemmaNotConfiguredError(GemmaError):
    def __init__(self) -> None:
        super().__init__(
            "AI assistant is not configured on this server. You can fill out the Analyze form manually.",
            status_code=503,
            code="ASSISTANT_NOT_CONFIGURED",
        )


class GemmaTimeoutError(GemmaError):
    def __init__(self, deadline_seconds: float) -> None:
        super().__init__(
            f"The AI assistant exceeded the {int(deadline_seconds)}-second response deadline. "
            "No values were filled automatically — please retry or complete the form manually.",
            status_code=504,
            code="ASSISTANT_TIMEOUT",
        )


class GemmaUnavailableError(GemmaError):
    def __init__(
        self,
        message: str = (
            "The AI assistant models are temporarily unavailable (HTTP 503/429 or connection issue). "
            "No values were filled automatically — please retry shortly or complete the form manually."
        ),
    ) -> None:
        super().__init__(message, status_code=503, code="ASSISTANT_UNAVAILABLE")


class GemmaBadResponseError(GemmaError):
    def __init__(
        self,
        message: str = "The AI assistant returned an invalid response. Please fill or edit the form manually.",
    ) -> None:
        super().__init__(message, status_code=502, code="ASSISTANT_BAD_RESPONSE")


def extract_text_ignoring_thoughts(payload: dict[str, Any]) -> tuple[str, int, Optional[str]]:
    """Extract concatenated non-thought answer text from a generateContent response.

    Gemma 4 models may emit internal reasoning parts flagged with `thought: true`.
    Those parts MUST be skipped when reading the final JSON answer.
    """
    candidates = payload.get("candidates")
    if not isinstance(candidates, list) or not candidates:
        raise GemmaBadResponseError("The AI assistant returned no candidates.")

    first = candidates[0] if isinstance(candidates[0], dict) else {}
    finish_reason = first.get("finishReason")
    content = first.get("content") if isinstance(first.get("content"), dict) else {}
    parts = content.get("parts")
    if not isinstance(parts, list) or not parts:
        raise GemmaBadResponseError("The AI assistant returned an empty response.")

    thought_count = 0
    answer_chunks: list[str] = []
    for part in parts:
        if not isinstance(part, dict):
            continue
        if part.get("thought") is True:
            thought_count += 1
            continue
        text = part.get("text")
        if isinstance(text, str):
            answer_chunks.append(text)

    combined = "".join(answer_chunks).strip()
    if finish_reason == "MAX_TOKENS":
        raise GemmaBadResponseError(
            "The AI assistant response was truncated before finishing. Try a shorter product description."
        )
    if not combined:
        raise GemmaBadResponseError("The AI assistant returned no structured answer text.")
    return combined, thought_count, finish_reason


class GemmaClient:
    def __init__(
        self,
        api_key: Optional[str] = None,
        model: Optional[str] = None,
        fallback_model: Optional[str] = None,
        base_url: Optional[str] = None,
        timeout_seconds: Optional[float] = None,
        total_deadline_seconds: Optional[float] = None,
        max_retries_per_model: Optional[int] = None,
        backoff_base_seconds: Optional[float] = None,
        backoff_max_seconds: Optional[float] = None,
        thinking_level: Optional[str] = None,
        _sleep: Optional[Callable[[float], Awaitable[None]]] = None,
        _jitter: Optional[Callable[[float, float], float]] = None,
        _clock: Optional[Callable[[], float]] = None,
    ) -> None:
        self._api_key = api_key if api_key is not None else settings.GEMMA_API_KEY
        self._model = (model if model is not None else settings.GEMMA_MODEL).strip()
        raw_fallback = fallback_model if fallback_model is not None else settings.GEMMA_FALLBACK_MODEL
        self._fallback_model = (raw_fallback or "").strip()
        self._base_url = (base_url if base_url is not None else settings.GEMMA_API_BASE_URL).rstrip("/")
        self._timeout_seconds = max(
            1.0, float(timeout_seconds if timeout_seconds is not None else settings.GEMMA_TIMEOUT_SECONDS)
        )
        self._total_deadline_seconds = max(
            self._timeout_seconds if total_deadline_seconds is None and timeout_seconds is not None else 1.0,
            float(
                total_deadline_seconds
                if total_deadline_seconds is not None
                else settings.GEMMA_TOTAL_DEADLINE_SECONDS
            ),
        )
        self._max_retries_per_model = max(
            0,
            int(
                max_retries_per_model
                if max_retries_per_model is not None
                else settings.GEMMA_MAX_RETRIES_PER_MODEL
            ),
        )
        self._backoff_base_seconds = max(
            0.0,
            float(
                backoff_base_seconds
                if backoff_base_seconds is not None
                else settings.GEMMA_BACKOFF_BASE_SECONDS
            ),
        )
        self._backoff_max_seconds = max(
            self._backoff_base_seconds,
            float(
                backoff_max_seconds
                if backoff_max_seconds is not None
                else settings.GEMMA_BACKOFF_MAX_SECONDS
            ),
        )
        self._thinking_level = (
            thinking_level if thinking_level is not None else settings.GEMMA_THINKING_LEVEL
        ).strip()
        self._sleep = _sleep or asyncio.sleep
        self._jitter = _jitter or random.uniform
        self._clock = _clock or time.monotonic

    @property
    def is_configured(self) -> bool:
        return bool(self._api_key and self._api_key.strip())

    @property
    def model(self) -> str:
        return self._model

    @property
    def fallback_model(self) -> str:
        if self._fallback_model and self._fallback_model != self._model:
            return self._fallback_model
        return ""

    @property
    def model_chain(self) -> list[str]:
        chain = [self._model]
        if self.fallback_model:
            chain.append(self.fallback_model)
        return chain

    def _compute_backoff_delay(self, retry_index: int) -> float:
        base = min(self._backoff_max_seconds, self._backoff_base_seconds * (2 ** retry_index))
        jitter = self._jitter(0.0, base * 0.5) if base > 0 else 0.0
        return min(self._backoff_max_seconds, base + jitter)

    async def generate_json_with_metadata(
        self,
        *,
        system_prompt: str,
        user_text: str,
        response_json_schema: dict[str, Any],
        max_output_tokens: int = 2048,
    ) -> GemmaGenerationResult:
        """Call Gemma generateContent with bounded retries, fallback, and strict overall deadline."""
        if not self.is_configured:
            raise GemmaNotConfiguredError()

        generation_config: dict[str, Any] = {
            "temperature": 0.0,
            "maxOutputTokens": max_output_tokens,
            "responseMimeType": "application/json",
            "responseJsonSchema": response_json_schema,
        }
        if self._thinking_level:
            generation_config["thinkingConfig"] = {"thinkingLevel": self._thinking_level}

        request_body: dict[str, Any] = {
            "system_instruction": {
                "role": "system",
                "parts": [{"text": system_prompt}],
            },
            "contents": [
                {
                    "role": "user",
                    "parts": [{"text": user_text}],
                }
            ],
            "generationConfig": generation_config,
        }

        headers = {
            "x-goog-api-key": self._api_key.strip(),
            "Content-Type": "application/json",
        }

        start_mono = self._clock()
        deadline = start_mono + self._total_deadline_seconds
        total_attempts = 0
        models = self.model_chain
        last_failure_kind: Optional[str] = None
        last_status_code: Optional[int] = None

        for model_idx, current_model in enumerate(models):
            url = f"{self._base_url}/models/{current_model}:generateContent"
            max_attempts = 1 + self._max_retries_per_model
            is_fallback = model_idx > 0

            for attempt_idx in range(max_attempts):
                remaining = deadline - self._clock()
                if remaining < _MIN_ATTEMPT_BUDGET_SECONDS:
                    logger.warning(
                        "Gemma overall deadline reached before attempt (model=%s, total_attempts=%d, deadline_s=%.1f)",
                        current_model,
                        total_attempts,
                        self._total_deadline_seconds,
                    )
                    if last_failure_kind == "unavailable":
                        raise GemmaUnavailableError()
                    raise GemmaTimeoutError(self._total_deadline_seconds)

                per_attempt_timeout = min(self._timeout_seconds, remaining)
                total_attempts += 1
                timeout = httpx.Timeout(per_attempt_timeout)
                attempt_t0 = self._clock()
                retryable = False

                try:
                    async with httpx.AsyncClient(timeout=timeout) as client:
                        resp = await client.post(url, headers=headers, json=request_body)
                except httpx.TimeoutException:
                    last_failure_kind = "timeout"
                    last_status_code = None
                    retryable = True
                    logger.warning(
                        "Gemma request timed out (model=%s, attempt=%d/%d, timeout_s=%.1f)",
                        current_model,
                        attempt_idx + 1,
                        max_attempts,
                        per_attempt_timeout,
                    )
                except httpx.HTTPError as exc:
                    last_failure_kind = "unavailable"
                    last_status_code = None
                    retryable = True
                    logger.warning(
                        "Gemma transport error (model=%s, attempt=%d/%d): %s",
                        current_model,
                        attempt_idx + 1,
                        max_attempts,
                        type(exc).__name__,
                    )
                else:
                    attempt_ms = int((self._clock() - attempt_t0) * 1000)

                    if resp.status_code in _RETRYABLE_STATUS_CODES:
                        last_failure_kind = "unavailable"
                        last_status_code = resp.status_code
                        retryable = True
                        up_status, up_msg = extract_safe_upstream_error(resp, self._api_key)
                        logger.warning(
                            "Gemma API temporary error (status=%d, model=%s, attempt=%d/%d, latency_ms=%d, upstream_status=%s, upstream_message=%s)",
                            resp.status_code,
                            current_model,
                            attempt_idx + 1,
                            max_attempts,
                            attempt_ms,
                            up_status,
                            up_msg,
                        )
                    elif resp.status_code in (401, 403):
                        up_status, up_msg = extract_safe_upstream_error(resp, self._api_key)
                        logger.warning(
                            "Gemma API authentication error (status=%d, model=%s, latency_ms=%d, upstream_status=%s, upstream_message=%s)",
                            resp.status_code,
                            current_model,
                            attempt_ms,
                            up_status,
                            up_msg,
                        )
                        raise GemmaError(
                            "AI assistant authentication failed on the server. Please fill the form manually.",
                            status_code=502,
                            code="ASSISTANT_AUTH_ERROR",
                        )
                    elif resp.status_code >= 400 and resp.status_code < 500:
                        up_status, up_msg = extract_safe_upstream_error(resp, self._api_key)
                        logger.warning(
                            "Gemma API client error (status=%d, model=%s, latency_ms=%d, upstream_status=%s, upstream_message=%s)",
                            resp.status_code,
                            current_model,
                            attempt_ms,
                            up_status,
                            up_msg,
                        )
                        raise GemmaError(
                            "The AI assistant request could not be completed. Please try again or fill the form manually.",
                            status_code=502,
                            code="ASSISTANT_REQUEST_ERROR",
                        )
                    elif resp.status_code >= 500:
                        up_status, up_msg = extract_safe_upstream_error(resp, self._api_key)
                        logger.warning(
                            "Gemma API server error (status=%d, model=%s, latency_ms=%d, upstream_status=%s, upstream_message=%s)",
                            resp.status_code,
                            current_model,
                            attempt_ms,
                            up_status,
                            up_msg,
                        )
                        raise GemmaError(
                            "The AI assistant encountered an upstream error. Please try again later.",
                            status_code=502,
                        )
                    else:
                        try:
                            payload = resp.json()
                        except ValueError:
                            raise GemmaBadResponseError("The AI assistant returned malformed JSON.")

                        if not isinstance(payload, dict):
                            raise GemmaBadResponseError("The AI assistant returned an unexpected payload shape.")

                        answer_text, thought_count, _finish_reason = extract_text_ignoring_thoughts(payload)
                        total_latency_ms = int((self._clock() - start_mono) * 1000)
                        logger.info(
                            "Gemma extraction completed (model=%s, fallback_used=%s, attempts=%d, latency_ms=%d, thought_parts_ignored=%d)",
                            current_model,
                            is_fallback,
                            total_attempts,
                            total_latency_ms,
                            thought_count,
                        )
                        return GemmaGenerationResult(
                            text=answer_text,
                            model_used=current_model,
                            fallback_used=is_fallback,
                            attempts=total_attempts,
                            latency_ms=total_latency_ms,
                            thought_parts_ignored=thought_count,
                        )

                if not retryable:
                    break

                has_more_retries_this_model = attempt_idx + 1 < max_attempts
                has_fallback_model = model_idx + 1 < len(models)
                if not has_more_retries_this_model and not has_fallback_model:
                    break

                delay = self._compute_backoff_delay(attempt_idx if has_more_retries_this_model else 0)
                remaining_after = deadline - self._clock()
                if remaining_after - delay < _MIN_ATTEMPT_BUDGET_SECONDS:
                    logger.warning(
                        "Gemma overall deadline leaves insufficient time for backoff (model=%s, remaining_s=%.2f, delay_s=%.2f)",
                        current_model,
                        remaining_after,
                        delay,
                    )
                    if last_failure_kind == "unavailable":
                        raise GemmaUnavailableError()
                    raise GemmaTimeoutError(self._total_deadline_seconds)

                if delay > 0:
                    await self._sleep(delay)

        if last_failure_kind == "timeout":
            raise GemmaTimeoutError(self._total_deadline_seconds)
        if last_status_code == 429:
            raise GemmaUnavailableError(
                "Both the primary and fallback AI assistant models are temporarily rate-limited (HTTP 429). "
                "No values were filled automatically — please retry shortly or complete the form manually."
            )
        if last_status_code == 503:
            raise GemmaUnavailableError(
                "The primary and fallback AI assistant models are temporarily unavailable (HTTP 503 — high demand). "
                "No values were filled automatically — please retry shortly or complete the form manually."
            )
        if len(models) > 1:
            raise GemmaUnavailableError(
                "Both the primary and fallback AI assistant models are temporarily unavailable. "
                "No values were filled automatically — please retry shortly or complete the form manually."
            )
        raise GemmaUnavailableError()

    async def generate_json(
        self,
        *,
        system_prompt: str,
        user_text: str,
        response_json_schema: dict[str, Any],
        max_output_tokens: int = 2048,
    ) -> tuple[str, int, int]:
        """Backward-compatible wrapper returning (answer_text, latency_ms, thought_parts_ignored)."""
        result = await self.generate_json_with_metadata(
            system_prompt=system_prompt,
            user_text=user_text,
            response_json_schema=response_json_schema,
            max_output_tokens=max_output_tokens,
        )
        return result.text, result.latency_ms, result.thought_parts_ignored
