"""
Configuration settings for the Outage Prediction System
"""
from pydantic_settings import BaseSettings
from pydantic import field_validator
from typing import Optional
import os


class Settings(BaseSettings):
    # Application Settings
    APP_NAME: str = "AI-Powered Outage Prediction System"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False

    @field_validator("DEBUG", mode="before")
    @classmethod
    def parse_debug_flag(cls, value):
        """Allow environment mode strings (for example 'release') for DEBUG."""
        if isinstance(value, bool):
            return value
        if isinstance(value, str):
            normalized = value.strip().lower()
            if normalized in {"1", "true", "yes", "on", "debug", "development", "dev"}:
                return True
            if normalized in {"0", "false", "no", "off", "release", "production", "prod"}:
                return False
        return value
    
    # Server Settings
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    WORKERS: int = 4
    
    # Database Settings
    DATABASE_URL: str = os.getenv(
        "DATABASE_URL",
        "postgresql://user:password@localhost:5432/outage_prediction"
    )
    
    # Azure Settings
    AZURE_OPENAI_API_KEY: str = os.getenv("AZURE_OPENAI_API_KEY", "")
    AZURE_OPENAI_ENDPOINT: str = os.getenv("AZURE_OPENAI_ENDPOINT", "")
    AZURE_OPENAI_DEPLOYMENT: str = os.getenv("AZURE_OPENAI_DEPLOYMENT", "gpt-4")
    AZURE_OPENAI_API_VERSION: str = "2024-02-15-preview"
    
    # Site24x7 API Settings (OAuth2)
    SITE24X7_CLIENT_ID: str = os.getenv("SITE24X7_CLIENT_ID", "")
    SITE24X7_CLIENT_SECRET: str = os.getenv("SITE24X7_CLIENT_SECRET", "")
    SITE24X7_ORG_ID: str = os.getenv("SITE24X7_ORG_ID", "")
    SITE24X7_REFRESH_TOKEN: str = os.getenv("SITE24X7_REFRESH_TOKEN", "")
    SITE24X7_API_URL: str = "https://www.site24x7.com/api"
    
    # ML Model Settings
    MODEL_PATH: str = "models/outage_model.pkl"
    PREDICTION_WINDOW_HOURS: int = 24  # Predict outages 24 hours ahead
    MIN_CONFIDENCE_THRESHOLD: float = 0.3  # Lower threshold to ensure predictions are created
    
    # Monitoring Settings
    MONITORING_INTERVAL_SECONDS: int = 300  # 5 minutes
    HISTORICAL_DATA_RETENTION_DAYS: int = 90
    
    # Reporting Settings
    REPORT_GENERATION_HOUR: int = 9  # 9 AM daily
    REPORT_FORMAT: str = "pdf"  # pdf, html, json
    
    # Alerting Settings
    ALERT_ENABLED: bool = True
    ALERT_EMAIL: Optional[str] = None
    SLACK_WEBHOOK_URL: Optional[str] = None
    ALERT_CHANNELS: list = ["email", "slack", "webhook"]
    
    # Logging Settings
    LOG_LEVEL: str = "INFO"
    LOG_FILE: str = "logs/app.log"
    
    class Config:
        env_file = ".env"
        case_sensitive = True


settings = Settings()
