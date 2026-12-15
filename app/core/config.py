from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    app_name: str = "SPSE Scraper API"
    base_url: str = "https://spse.inaproc.id/lkpp"
    database_url: str = "sqlite:///./spse.db"

    tahun: int = 2026
    page_size: int = 100
    request_delay: float = 1.0
    max_retries: int = 3

    scrape_tender: bool = True
    scrape_nontender: bool = True
    scrape_detail: bool = True

    # Filter wilayah hasil scraping. Kosong = tanpa filter.
    # Nilai yang didukung: "jawa", nama provinsi Jawa (mis. "jawa barat"),
    # atau nama kabupaten/kota Jawa (mis. "kota bandung").
    filter_wilayah: str = ""

    # Saklar utama scheduler. Bila False, auto-scrape tidak dijalankan walau
    # mode di database = "auto". Scraping manual tetap bisa lewat endpoint.
    scheduler_enabled: bool = True
    # Nilai default saat baris pengaturan pertama kali dibuat.
    scrape_cron: str = "0 */6 * * *"
    scrape_timezone: str = "Asia/Jakarta"

    log_level: str = "INFO"

    # Auth
    secret_key: str = "change-me-in-production-please-use-a-long-random-string"
    access_token_expire_minutes: int = 60 * 8


settings = Settings()
