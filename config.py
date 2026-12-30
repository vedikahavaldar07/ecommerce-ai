from dataclasses import dataclass
from pathlib import Path
from dotenv import load_dotenv
import os


PROJECT_ROOT = Path(__file__).resolve().parents[1]
load_dotenv(PROJECT_ROOT / ".env")


@dataclass(frozen=True)
class Settings:
    gemini_api_key: str | None
    gemini_model: str
    max_output_tokens: int
    max_input_characters: int
    max_requests_per_minute: int
    api_timeout_seconds: float
    max_products_per_request: int

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            gemini_api_key=os.getenv("GEMINI_API_KEY") or None,
            gemini_model=os.getenv("GEMINI_MODEL", "gemini-3.1-flash-lite").strip(),
            max_output_tokens=_positive_int("MAX_OUTPUT_TOKENS", 500),
            max_input_characters=_positive_int("MAX_INPUT_CHARACTERS", 2000),
            max_requests_per_minute=_positive_int("MAX_REQUESTS_PER_MINUTE", 10),
            api_timeout_seconds=_positive_float("GEMINI_TIMEOUT_SECONDS", 20.0),
            max_products_per_request=_positive_int("MAX_PRODUCTS_PER_REQUEST", 8),
        )

    def validate(self) -> None:
        if not self.gemini_model:
            raise ValueError("GEMINI_MODEL cannot be empty.")
        if self.max_output_tokens > 500:
            raise ValueError("MAX_OUTPUT_TOKENS cannot exceed 500.")
        if self.max_input_characters > 2000:
            raise ValueError("MAX_INPUT_CHARACTERS cannot exceed 2000.")
        if self.max_products_per_request > 10:
            raise ValueError("MAX_PRODUCTS_PER_REQUEST cannot exceed 10.")


def _positive_int(name: str, default: int) -> int:
    value = os.getenv(name, str(default))
    try:
        parsed = int(value)
    except ValueError as exc:
        raise ValueError(f"{name} must be an integer.") from exc
    if parsed <= 0:
        raise ValueError(f"{name} must be greater than zero.")
    return parsed


def _positive_float(name: str, default: float) -> float:
    value = os.getenv(name, str(default))
    try:
        parsed = float(value)
    except ValueError as exc:
        raise ValueError(f"{name} must be a number.") from exc
    if parsed <= 0:
        raise ValueError(f"{name} must be greater than zero.")
    return parsed


settings = Settings.from_env()
