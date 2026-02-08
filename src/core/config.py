"""Application configuration loaded from environment variables."""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings sourced from .env file or environment variables.

    Attributes:
        shutdown_timeout_seconds: Maximum time to wait for connections to close
            during graceful shutdown.
        shutdown_log_interval_seconds: Interval between shutdown progress log messages.
        broadcast_interval_seconds: Interval between periodic broadcast messages.
        log_file_path: Path to the rotating log file.
        log_file_max_bytes: Maximum size of a single log file before rotation.
        log_file_backup_count: Number of rotated log file backups to retain.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    shutdown_timeout_seconds: int = 1800
    shutdown_log_interval_seconds: int = 5
    broadcast_interval_seconds: int = 10
    log_file_path: str = "logs/app.log"
    log_file_max_bytes: int = 5 * 1024 * 1024  # 5 MB
    log_file_backup_count: int = 5


settings = Settings()
