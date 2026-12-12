"""Centralised settings loaded from environment variables (and an optional .env file)."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict
from sqlalchemy import URL, make_url

BASE_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BASE_DIR / ".env", env_file_encoding="utf-8", extra="ignore")

    # --- application ---------------------------------------------------------
    environment: Literal["development", "test", "production"] = "development"
    app_name: str = "TenderIQ Bangladesh API"
    log_level: str = "INFO"
    log_json: bool = True

    # --- database (MySQL 8) --------------------------------------------------
    mysql_user: str = "tenderiq_user"
    mysql_password: SecretStr = SecretStr("")
    mysql_host: str = "localhost"
    mysql_port: int = 3306
    mysql_database: str = "tenderiq_db"
    #: Optional full SQLAlchemy URL; overrides the MYSQL_* values (used by tests).
    database_url: SecretStr | None = None
    db_echo: bool = False
    #: CA bundle path. When set, MySQL connections use TLS (required by TiDB Cloud), e.g. /etc/ssl/certs/ca-certificates.crt
    mysql_ssl_ca: str | None = None
    db_pool_size: int = Field(default=10, ge=1)
    db_max_overflow: int = Field(default=20, ge=0)

    # --- auth ----------------------------------------------------------------
    jwt_secret_key: SecretStr = Field(default=SecretStr(""), description="At least 32 random characters")
    jwt_issuer: str = "tenderiq"
    access_token_minutes: int = 15
    refresh_token_days: int = 7
    cookie_secure: bool = False  # set true behind HTTPS
    cookie_samesite: Literal["lax", "strict", "none"] = "lax"
    cookie_domain: str | None = None
    access_cookie_name: str = "tiq_access"
    refresh_cookie_name: str = "tiq_refresh"
    csrf_cookie_name: str = "tiq_csrf"
    csrf_header_name: str = "X-CSRF-Token"
    login_max_attempts: int = 10
    login_window_minutes: int = 15

    # --- CORS ----------------------------------------------------------------
    cors_origins: Annotated[list[str], NoDecode] = ["http://localhost:5173", "http://127.0.0.1:5173"]

    # --- hosting (single-service deployment, e.g. Render) ---------------------
    #: Folder with the built React app (frontend/dist). When set, the API also serves the web app.
    frontend_dist_dir: Path | None = None
    #: Run the PDF extraction worker as a background thread inside the API process.
    run_worker_in_api: bool = False

    # --- storage -------------------------------------------------------------
    storage_dir: Path = BASE_DIR / "storage" / "private"
    max_tender_pdf_mb: int = 20
    max_company_document_mb: int = 10
    max_import_csv_mb: int = 50

    # --- ML ------------------------------------------------------------------
    ml_model_path: Path = BASE_DIR / "ml_models" / "tenderiq_domain_classification_pipeline.pkl"
    ml_labels_path: Path = BASE_DIR / "ml_models" / "domain_labels.json"
    ml_model_sha256: str | None = None
    ml_allow_sklearn_version_mismatch: bool = False

    # --- PDF / OCR -----------------------------------------------------------
    ocr_enabled: bool = True
    ocr_language: str = "eng"
    tesseract_cmd: str | None = None
    pdf_max_pages: int = 300
    worker_poll_seconds: float = 3.0
    job_max_attempts: int = 3

    # --- e-mail digest (python -m app.cli send-notifications) -------------------
    #: Without an SMTP host the e-mails are written as .eml files to <storage_dir>/outbox (nothing is sent).
    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_user: str | None = None
    smtp_password: SecretStr = SecretStr("")
    smtp_starttls: bool = True
    #: Implicit TLS (port 465) instead of STARTTLS (port 587).
    smtp_ssl: bool = False
    mail_from: str = "TenderIQ Bangladesh <no-reply@tenderiq.local>"
    #: Front-end address used for links inside e-mails.
    app_base_url: str = "http://localhost:5173"

    # --- e-mail codes (OTP): account verification and password reset ----------------
    #: Company users must confirm their e-mail with a code before using the app.
    require_email_verification: bool = True
    otp_minutes: int = Field(default=10, ge=1, le=60)
    otp_max_attempts: int = Field(default=5, ge=1, le=10)
    #: Minimum gap before another code can be sent to the same account.
    otp_resend_seconds: int = Field(default=60, ge=0)

    # --- company verification ----------------------------------------------------
    #: Until an administrator approves the trade licence and TIN, a company can only browse:
    #: eligibility checks, tracking, tender PDF upload and e-mail digests are locked.
    require_company_verification: bool = True

    # --- e-GP daily scraper ----------------------------------------------------
    egp_base_url: str = "https://eprocure.gov.bd"
    egp_request_delay_seconds: float = Field(default=3.0, ge=1.0)
    egp_page_size: int = Field(default=50, ge=10, le=100)
    egp_max_pages: int = Field(default=100, ge=1)
    #: First run only: how far back to collect (no backfill beyond this).
    egp_first_run_hours: int = Field(default=24, ge=1)
    #: Later runs re-read this many hours before the newest tender of the last successful run.
    egp_overlap_hours: int = Field(default=12, ge=0)

    @field_validator("storage_dir", "ml_model_path", "ml_labels_path", mode="after")
    @classmethod
    def _relative_to_project(cls, value: Path) -> Path:
        """Relative paths in .env are resolved against the backend folder, not the shell's current directory."""
        return value if value.is_absolute() else BASE_DIR / value

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _split_origins(cls, v: object) -> object:
        if isinstance(v, str) and not v.strip().startswith("["):
            return [o.strip() for o in v.split(",") if o.strip()]
        return v

    @property
    def sqlalchemy_url(self) -> URL:
        if self.database_url and self.database_url.get_secret_value():
            return make_url(self.database_url.get_secret_value())
        return URL.create(
            drivername="mysql+pymysql",
            username=self.mysql_user,
            password=self.mysql_password.get_secret_value() or None,
            host=self.mysql_host,
            port=self.mysql_port,
            database=self.mysql_database,
            query={"charset": "utf8mb4", **({"ssl_ca": self.mysql_ssl_ca} if self.mysql_ssl_ca else {})},
        )

    def validate_for_runtime(self) -> None:
        """Fail fast on unsafe configuration (called at API/worker startup)."""
        secret = self.jwt_secret_key.get_secret_value()
        if len(secret) < 32:
            raise RuntimeError("JWT_SECRET_KEY must be set to at least 32 random characters (see .env.example).")
        if self.environment == "production" and not self.cookie_secure:
            raise RuntimeError("COOKIE_SECURE must be true in production.")


@lru_cache
def get_settings() -> Settings:
    return Settings()
