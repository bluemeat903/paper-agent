"""
Application settings and configuration
"""
import os
from functools import lru_cache
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings"""

    # API Keys
    glm_api_key: str = os.getenv("GLM_API_KEY", "")
    admin_token: str = os.getenv("ADMIN_TOKEN", "change-this-in-production")
    jwt_secret: str = os.getenv("JWT_SECRET", "your-super-secret-jwt-key-change-in-production")

    # GLM API Configuration
    glm_base_url: str = "https://open.bigmodel.cn/api/paas/v4"
    glm_endpoint: str = "https://open.bigmodel.cn/api/paas/v4/chat/completions"
    glm_model: str = "glm-4-flash"  # Fast model for quick responses
    glm_temperature: float = 0.2
    glm_top_p: float = 0.6
    glm_max_tokens: int = 3072  # Increased for complete scoring responses
    glm_timeout: int = 60

    # Database - Use absolute path to prevent multiple database files
    database_url: str = f"sqlite+aiosqlite:///{os.path.dirname(os.path.abspath(__file__))}/paper_agent.db"

    # Timezone
    timezone: str = os.getenv("TZ", "America/New_York")

    # arXiv Configuration
    arxiv_api_base: str = "http://export.arxiv.org/api/query"
    arxiv_default_max_results: int = 100

    # CORS
    cors_origins: list[str] = [
        "http://localhost:3000",
        "http://localhost:3001",
        "http://localhost:8080",
        "http://10.176.42.41:3000",
        "http://10.176.42.41:2222",
        "http://10.176.42.41:8000",
        "http://10.176.42.41:8080",
        "http://10.176.42.41"
    ]

    # Rate Limiting (requests per minute per IP)
    rate_limit_per_minute: int = 30

    # Writer Configuration
    writer_max_context_chars: int = int(os.getenv("WRITER_MAX_CONTEXT_CHARS", "6000"))

    # Default scoring weights
    default_weights: dict[str, float] = {
        "novelty": 0.25,
        "technical_depth": 0.25,
        "empirical_rigor": 0.20,
        "clarity": 0.15,
        "relevance": 0.15
    }

    class Config:
        env_file = ".env"
        case_sensitive = False
        extra = "ignore"  # Ignore extra fields from .env


@lru_cache()
def get_settings() -> Settings:
    """Get cached settings instance"""
    return Settings()
