"""Settings, read from environment variables or a .env file."""
from functools import lru_cache
from typing import Literal, Optional

from pydantic_settings import BaseSettings, SettingsConfigDict

Provider = Literal["local", "sarvam", "openai"]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_ignore_empty=True, extra="ignore")

    database_url: str = "sqlite:///./dictation.db"
    admin_username: str = "admin"
    admin_password: Optional[str] = None      # creates the first account when there are none
    cookie_secure: bool = True                # set false only for plain-http development
    session_days: int = 7

    # Speech. One default, with an override per language so the benchmark winner can be used for each.
    asr_provider: Provider = "local"
    asr_provider_en: Optional[Provider] = None
    asr_provider_hi: Optional[Provider] = None
    asr_provider_mr: Optional[Provider] = None
    whisper_model: str = "small"
    whisper_device: str = "auto"
    whisper_compute_type: str = "default"
    sarvam_api_key: Optional[str] = None
    sarvam_model: str = "saaras:v4"
    sarvam_mode: str = "transcribe"
    asr_base_url: Optional[str] = None        # OpenAI-compatible, for example https://host/v1
    asr_api_key: Optional[str] = None
    asr_model: str = "whisper-large-v3"

    # Structuring LLM: any OpenAI-compatible endpoint. Unset means rules only.
    llm_base_url: Optional[str] = None
    llm_api_key: Optional[str] = None
    llm_model: str = "Qwen/Qwen3-4B"
    llm_json_mode: bool = True
    llm_timeout_s: float = 30

    max_audio_mb: int = 15
    max_audio_s: int = 180
    low_word_prob: float = 0.5
    asr_cost_per_hour: float = 30             # rupees, for the pilot report only
    typing_baseline_s: Optional[float] = None # median seconds per typed question, from week 0
    export_columns_file: Optional[str] = None
    static_dir: str = "static"

    def provider_for(self, lang: str) -> str:
        return getattr(self, f"asr_provider_{lang}") or self.asr_provider


@lru_cache
def get_settings() -> Settings:
    return Settings()
