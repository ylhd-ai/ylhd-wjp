"""Application configuration using pydantic-settings."""
from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    # Database
    database_url: str = "mysql+aiomysql://damo:damo123@localhost:3306/damo"

    # Redis
    redis_url: str = "redis://localhost:6379/0"

    # JWT
    jwt_secret: str = "dev-secret-change-in-production"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 480  # 8 hours

    # App
    app_name: str = "工业流程多Agent系统"
    debug: bool = True

    # WeChat Work
    wecom_corpid: str = ""
    wecom_agentid: int = 1000002
    wecom_secret: str = ""            # 消息推送 Secret
    wecom_contact_secret: str = ""    # 通讯录同步 Secret（Phase 3 预留）
    app_base_url: str = "http://192.168.1.100"

    # Timeout
    timeout_first_minutes: int = 30
    timeout_repeat_minutes: int = 15
    timeout_max_reminders: int = 5
    timeout_escalation_after: int = 3  # 第 N 次超时后通知 admin

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


@lru_cache()
def get_settings() -> Settings:
    return Settings()