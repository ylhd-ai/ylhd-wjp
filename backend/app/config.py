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
    session_idle_timeout_minutes: int = 60  # 1 hour without user activity

    # App
    app_name: str = "Industrial Flow Multi-Agent System"
    debug: bool = True

    # Kingdee read-only integration
    kingdee_base_url: str = ""
    kingdee_acct_id: str = ""
    kingdee_username: str = ""
    kingdee_password: str = ""
    kingdee_lcid: int = 2052
    kingdee_timeout_seconds: int = 30
    kingdee_page_size: int = 100
    kingdee_max_retries: int = 2
    kingdee_retry_backoff_seconds: float = 1
    kingdee_session_reconnect_attempts: int = 2
    kingdee_session_refresh_minutes: int = 90
    kingdee_purchase_order_creator_field: str = "FCreatorId.FName"
    erp_enabled: bool = False
    erp_status_sync_interval_minutes: int = 2
    erp_material_sync_interval_minutes: int = 15
    erp_material_sync_scan_seconds: int = 30
    # MES read-only integration; secrets are supplied only by environment.
    mes_base_url: str = "http://10.0.0.253"
    mes_access_key_id: str = ""
    mes_access_key_secret: str = ""
    mes_time_window_hours: int = 24
    mes_qps_limit: int = 10
    # WeChat Work
    wecom_corpid: str = ""
    wecom_agentid: int = 1000002
    wecom_secret: str = ""
    wecom_callback_token: str = ""
    wecom_encoding_aes_key: str = ""
    wecom_sync_interval_minutes: int = 30
    app_base_url: str = "http://localhost:8000"
    app_internal_url: str = "http://backend:8001"

    # Timeout
    timeout_first_minutes: int = 30
    timeout_repeat_minutes: int = 15
    timeout_max_reminders: int = 5
    timeout_escalation_after: int = 3

    # Inquiry file lifecycle
    inquiry_staging_root: str = "E:/数据文件/询案暂存"
    inquiry_archive_root: str = "E:/最终的共享文件"
    inquiry_max_file_bytes: int = 20 * 1024 * 1024
    inquiry_max_files: int = 100

    # OnlyOffice Document Server
    onlyoffice_url: str = "http://localhost/onlyoffice"
    onlyoffice_internal_url: str = "http://onlyoffice"
    onlyoffice_jwt_secret: str = "onlyoffice-change-me"

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        extra = "ignore"


@lru_cache()
def get_settings() -> Settings:
    return Settings()
