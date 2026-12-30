import asyncio
import json
import re
from concurrent.futures import ThreadPoolExecutor
from google import genai
from google.genai import types
from pydantic import ValidationError

if __package__:
    from .config import settings
    from .prompts import SYSTEM_PROMPT, build_user_prompt
    from .schemas import AIResponse
else:
    from config import settings
    from prompts import SYSTEM_PROMPT, build_user_prompt
    from schemas import AIResponse


UNAVAILABLE = "Sorry, this information is not available in our product catalogue."
SHOPPING_ONLY = "I only assist with shopping-related questions about this website and its products."
INVALID_AI = "The shopping assistant could not produce a validated response. Please rephrase your question."
PRICE_PATTERN = re.compile(r"(?:₹|Rs\.?|INR)\s?\d[\d,.]*(?:\s?(?:rupees?|₹))?", re.I)


class MissingAPIKeyError(Exception):
    pass


class GeminiQuotaError(Exception):
    pass


class GeminiUnavailableError(Exception):
    pass


class GeminiTimeoutError(Exception):
    pass


class InvalidAIResponseError(Exception):
    pass


class AIService:
    def __init__(self, api_key: str | None = None, model: str | None = None,
                 max_output_tokens: int | None = None, timeout_seconds: float | None = None):
        self.api_key = api_key if api_key is not None else settings.gemini_api_key
        self.model = model or settings.gemini_model
        self.max_output_tokens = max_output_tokens or settings.max_output_tokens
        self.timeout_seconds = timeout_seconds or settings.api_timeout_seconds
        self._executor = ThreadPoolExecutor(max_workers=4)

    def _call_gemini(self, prompt: str) -> str:
        if not self.api_key:
            raise MissingAPIKeyError("GEMINI_API_KEY is missing.")
        client = genai.Client(api_key=self.api_key)
        try:
            interaction = client.interactions.create(
                model=self.model,
                system_instruction=SYSTEM_PROMPT,
                input=prompt,
                generation_config={
                    "max_output_tokens": self.max_output_tokens,
                    "temperature": 0.2,
                },
                response_format={
                    "type": "text",
                    "mime_type": "application/json",
                    "schema": AIResponse.model_json_schema(),
                },
            )
            output = getattr(interaction, "output_text", None)
            if not output:
                raise InvalidAIResponseError("Gemini returned no text.")
            return output
        except Exception as exc:
            text = str(exc).lower()
            if "quota" in text or "resource_exhausted" in text or "429" in text:
                raise GeminiQuotaError("Gemini quota exceeded.") from exc
            if "api key" in text or "api_key" in text or "401" in text or "403" in text:
                raise MissingAPIKeyError("Gemini API key is invalid.") from exc
            if "timeout" in text or "timed out" in text:
                raise GeminiTimeoutError("Gemini request timed out.") from exc
            raise GeminiUnavailableError("Gemini API unavailable.") from exc

    async def generate(self, message: str, products: list[dict], history: list[dict]) -> AIResponse:
        prompt = build_user_prompt(message, products, history)
        loop = asyncio.get_running_loop()
        try:
            raw = await asyncio.wait_for(
                loop.run_in_executor(self._executor, self._call_gemini, prompt),
                timeout=self.timeout_seconds,
            )
        except asyncio.TimeoutError as exc:
            raise GeminiTimeoutError("Gemini request timed out.") from exc
        return validate_ai_response(raw)


def validate_ai_response(raw: str) -> AIResponse:
    try:
        data = json.loads(raw)
        parsed = AIResponse.model_validate(data)
    except (json.JSONDecodeError, ValidationError, TypeError) as exc:
        raise InvalidAIResponseError("Invalid JSON response from Gemini.") from exc
    if not parsed.response.strip():
        raise InvalidAIResponseError("Gemini response text was empty.")
    if len(parsed.recommended_product_ids) > 10:
        raise InvalidAIResponseError("Too many recommended product IDs.")
    parsed.response = PRICE_PATTERN.sub("the catalogue price", parsed.response)
    return parsed
