from pydantic_settings import BaseSettings
from pydantic import Field
from typing import Optional
from functools import lru_cache


class Settings(BaseSettings):
    environment: str = Field(default="development", env="ENVIRONMENT")
    
    database_url: str = Field(
        default="sqlite:///./data/database/agent_eval.db",
        env="DATABASE_URL"
    )
    
    redis_url: str = Field(default="redis://localhost:6379/0", env="REDIS_URL")
    
    openai_api_key: Optional[str] = Field(default=None, env="OPENAI_API_KEY")
    anthropic_api_key: Optional[str] = Field(default=None, env="ANTHROPIC_API_KEY")
    
    secret_key: str = Field(default="dev-secret-key-change-in-production", env="SECRET_KEY")
    api_key_encryption_key: Optional[str] = Field(default=None, env="API_KEY_ENCRYPTION_KEY")
    
    log_level: str = Field(default="INFO", env="LOG_LEVEL")
    log_file: str = Field(default="./logs/agent_eval.log", env="LOG_FILE")
    
    celery_broker_url: str = Field(
        default="redis://localhost:6379/1",
        env="CELERY_BROKER_URL"
    )
    celery_result_backend: str = Field(
        default="redis://localhost:6379/2",
        env="CELERY_RESULT_BACKEND"
    )
    
    rate_limit_requests_per_minute: int = Field(default=60, env="RATE_LIMIT_REQUESTS_PER_MINUTE")
    rate_limit_tokens_per_minute: int = Field(default=90000, env="RATE_LIMIT_TOKENS_PER_MINUTE")
    
    max_concurrent_tests: int = Field(default=10, env="MAX_CONCURRENT_TESTS")
    test_timeout_seconds: int = Field(default=300, env="TEST_TIMEOUT_SECONDS")
    max_retries: int = Field(default=3, env="MAX_RETRIES")
    
    report_output_dir: str = Field(default="./reports", env="REPORT_OUTPUT_DIR")
    report_template_dir: str = Field(
        default="./src/web/templates/reports",
        env="REPORT_TEMPLATE_DIR"
    )
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = False


@lru_cache()
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
