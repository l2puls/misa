from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    TELEGRAM_BOT_TOKEN: str
    # Храним как строку — pydantic-settings v2 ломается при попытке
    # JSON-парсить "123,456" для list[int] до того как сработает validator
    ALLOWED_CHAT_IDS: str

    MONITOR_INTERVAL_MINUTES: int = 5
    ALERT_COOLDOWN_MINUTES: int = 30

    DB_PATH: str = "misa.db"
    LOG_LEVEL: str = "INFO"

    # Опциональный SOCKS5/HTTP прокси для обхода блокировок
    # Формат: socks5://user:pass@host:port  или  http://host:port
    PROXY_URL: str = ""

    DEFAULT_CPU_THRESHOLD: float = 90.0
    DEFAULT_RAM_THRESHOLD: float = 90.0
    DEFAULT_DISK_THRESHOLD: float = 85.0

    def chat_ids(self) -> list[int]:
        """Возвращает список разрешённых chat_id из строки через запятую."""
        return [int(x.strip()) for x in self.ALLOWED_CHAT_IDS.split(",") if x.strip()]


settings = Settings()
