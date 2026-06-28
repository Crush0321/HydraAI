"""Global configuration loaded from environment variables."""

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # Database
    database_url: str = "sqlite:///./hydraai.db"

    # Redis / Celery
    redis_url: str = "redis://localhost:6379/0"

    # MiMo LLM
    mimo_api_key: str = ""
    mimo_api_base: str = "https://api.mimo.ai/v1"
    mimo_model: str = "mimo-v2.5-pro"

    # WeChat Official Account
    wechat_app_id: str = ""
    wechat_app_secret: str = ""

    # Server酱 (notification)
    serverchan_key: str = ""

    # Filter thresholds
    score_pass_threshold: int = 35
    score_backup_threshold: int = 25

    model_config = {"env_file": ".env", "env_prefix": "HYDRA_"}


settings = Settings()
