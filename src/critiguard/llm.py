"""LangChain + Gemini boundary: chain building, bounded retries, error mapping. Original code
built on langchain-core and langchain-google-genai."""
import logging
import random
import time
from collections.abc import Callable
from typing import Any

from langchain_core.prompts import ChatPromptTemplate
from pydantic import BaseModel, ValidationError

from .config import Settings
from .exceptions import (
    CritiGuardError,
    LLMProviderError,
    LLMRateLimitError,
    LLMTimeoutError,
    OutputValidationError,
)
from .prompts import PromptSpec

log = logging.getLogger(__name__)


def build_chain(spec: PromptSpec, schema: type[BaseModel], settings: Settings) -> Any:
    """LCEL chain: ChatPromptTemplate | Gemini with native JSON-schema structured output."""
    from langchain_google_genai import ChatGoogleGenerativeAI  # lazy: keeps tests offline

    if settings.google_api_key is None:
        raise LLMProviderError("GOOGLE_API_KEY is not set")
    try:
        model = ChatGoogleGenerativeAI(
            model=settings.gemini_model,
            api_key=settings.google_api_key.get_secret_value(),
            timeout=settings.llm_timeout_s,
            max_retries=0,  # retries are handled (and bounded) in invoke_validated
        )
    except (ValueError, TypeError) as exc:
        raise LLMProviderError(f"invalid model configuration: {exc}"[:200]) from exc
    prompt = ChatPromptTemplate.from_messages([("system", spec.system), ("human", spec.user)])
    return prompt | model.with_structured_output(schema, method="json_schema")


def _map_error(exc: Exception) -> CritiGuardError:
    name, msg = type(exc).__name__.lower(), str(exc).lower()
    if "timeout" in name or "timed out" in msg or "deadline" in msg:
        return LLMTimeoutError(str(exc)[:200])
    if "429" in msg or "resource_exhausted" in msg or "quota" in msg or "ratelimit" in name:
        return LLMRateLimitError(str(exc)[:200])
    return LLMProviderError(f"{type(exc).__name__}: {str(exc)[:200]}")


def invoke_validated(
    chain: Any,
    inputs: dict[str, Any],
    schema: type[BaseModel],
    *,
    max_retries: int = 2,
    post_validate: Callable[[Any], None] | None = None,
    sleep: Callable[[float], None] = time.sleep,
) -> Any:
    """Invoke with bounded retries. Provider failures back off; invalid output gets one
    repair hint per attempt. Raises a CritiGuardError subclass when attempts run out."""
    note = ""
    last: CritiGuardError = LLMProviderError("no attempt made")
    for attempt in range(max_retries + 1):
        try:
            out = chain.invoke({**inputs, "repair_note": note})
            if isinstance(out, dict):
                out = schema.model_validate(out)
            if not isinstance(out, schema):
                raise OutputValidationError("model returned no structured output")
            if post_validate:
                post_validate(out)
            return out
        except (ValidationError, OutputValidationError) as exc:
            last = exc if isinstance(exc, OutputValidationError) else OutputValidationError(
                str(exc)[:300])
            note = f"Your previous answer failed validation ({last.detail[:200]}). Fix it."
        except CritiGuardError:
            raise
        except Exception as exc:  # noqa: BLE001 - provider SDK errors vary; mapped to our own types
            last = _map_error(exc)
            if attempt < max_retries:
                sleep(min(3 * 2**attempt, 20) + random.random())
        log.warning("llm attempt %d failed: %s", attempt + 1, last.code)
    raise last
