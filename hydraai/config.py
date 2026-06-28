"""Global configuration loaded from environment variables."""

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # MiMo LLM
    mimo_api_key: str = ""
    mimo_api_base: str = "https://api.mimo.ai/v1"
    mimo_model: str = "mimo-v2.5-pro"

    # Filter thresholds
    score_pass_threshold: int = 35
    score_backup_threshold: int = 25

    # Data directory
    data_dir: str = "data"

    model_config = {"env_file": ".env", "env_prefix": "HYDRA_", "extra": "ignore"}


settings = Settings()
