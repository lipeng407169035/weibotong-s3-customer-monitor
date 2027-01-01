"""Application configuration loaded from environment variables."""
from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "威博通 S3 客户监控系统"
    app_env: str = "development"
    secret_key: str = "change-me-in-production-weibotong-s3-monitor-secret"
    access_token_expire_minutes: int = 720  # 12 hours

    # Database: PostgreSQL in Docker Compose, SQLite default for zero-config local run
    database_url: str = "sqlite:///./s3_monitor.db"

    # Provider modes: mock | real
    crm_provider: str = "mock"
    crm_api_base_url: str = ""
    crm_api_token: str = ""

    tender_provider: str = "mock"  # mock | aliyun_market | jianyu | qianlima | qcc_tender
    tender_api_base_url: str = ""
    tender_api_key: str = ""

    qcc_provider: str = "mock"  # mock | qcc_openapi
    qcc_api_base_url: str = "https://api.qichacha.com"
    qcc_app_key: str = ""
    qcc_secret_key: str = ""
    qcc_cache_days: int = 180

    # Optional EIP read-only verification (toggled via DB setting too)
    eip_provider: str = "mock"  # mock | http
    eip_api_base_url: str = ""
    eip_api_token: str = ""

    # DeepSeek Official API (China domestic compliant, outbound sanitized)
    deepseek_api_base_url: str = "https://api.deepseek.com/v1"
    deepseek_api_key: str = ""
    deepseek_model: str = "deepseek-chat"

    # WeCom Enterprise App Notification
    wecom_dry_run: bool = True
    wecom_corp_id: str = ""
    wecom_agent_id: str = ""
    wecom_secret: str = ""
    wecom_maintainer_userids: str = "ops_admin"
    web_base_url: str = "http://s3-monitor.internal"

    # Scheduler
    scheduler_enabled: bool = True
    timezone: str = "Asia/Shanghai"


@lru_cache
def get_settings() -> Settings:
    return Settings()
