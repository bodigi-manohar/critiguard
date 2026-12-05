"""Exception hierarchy. Original implementation."""


class CritiGuardError(Exception):
    """Base error. `detail` goes to logs only; `user_message` is safe to show."""

    code = "internal_error"
    status = 500
    user_message = "Something went wrong. Please try again."

    def __init__(self, detail: str = "") -> None:
        super().__init__(detail)
        self.detail = detail


class InputValidationError(CritiGuardError):
    code, status = "invalid_input", 422
    user_message = "The input is missing or not valid."


class SafetyPolicyViolation(CritiGuardError):
    code, status = "safety_policy_violation", 422
    user_message = "This request conflicts with the safety policy."


class LLMTimeoutError(CritiGuardError):
    code, status = "llm_timeout", 504
    user_message = "The AI service timed out."


class LLMRateLimitError(CritiGuardError):
    code, status = "llm_rate_limited", 429
    user_message = "The AI service is rate-limited. Try again shortly."


class LLMProviderError(CritiGuardError):
    code, status = "llm_provider_error", 502
    user_message = "The AI service failed."


class OutputValidationError(CritiGuardError):
    code, status = "output_invalid", 502
    user_message = "The AI response did not pass validation."


LLM_FAILURES = (LLMTimeoutError, LLMRateLimitError, LLMProviderError, OutputValidationError)
