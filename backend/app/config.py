from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BACKEND_DIR / ".env", extra="ignore")

    database_url: str = "postgresql+psycopg://postgres:admin123@127.0.0.1:5432/menu_images"
    media_dir: Path = BACKEND_DIR / "media"

    # API keys — leave blank to use the mock provider for that step.
    gemini_api_key: str = ""
    image_search_provider: str = "serpapi"  # serpapi | brave
    serpapi_api_key: str = ""
    brave_api_key: str = ""
    openai_api_key: str = ""

    # Models (check names against your key with `python -m scripts.check_keys`).
    gemini_read_model: str = "gemini-3.5-flash-lite"
    gemini_verify_model: str = "gemini-3.5-flash-lite"
    gemini_fallback_model: str = "gemini-3.1-flash-lite"  # used when the main model is overloaded
    gemini_timeout_seconds: int = 90
    openai_image_model: str = "gpt-image-2.5"
    openai_image_quality: str = "medium"  # low | medium | high
    openai_image_size: str = "1024x1024"

    # Upload limits
    max_upload_mb: int = 20
    max_pdf_pages: int = 10
    pdf_render_dpi: int = 150

    # Retrieval / verification
    candidates_per_dish: int = 5
    verify_min_score: int = 7  # 0-10; candidates below this are rejected
    max_generated_per_day: int = 10
    dish_workers: int = 4  # dishes processed in parallel

    @property
    def use_mock_gemini(self) -> bool:
        return not self.gemini_api_key

    @property
    def use_mock_search(self) -> bool:
        key = self.serpapi_api_key if self.image_search_provider == "serpapi" else self.brave_api_key
        return not key

    @property
    def use_mock_generate(self) -> bool:
        return not self.openai_api_key


@lru_cache
def get_settings() -> Settings:
    s = Settings()
    s.media_dir.mkdir(parents=True, exist_ok=True)
    return s
