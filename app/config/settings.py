import os
import re
from typing import Any, Dict, List, Optional

from pydantic import Field, root_validator, validator
from pydantic_settings import BaseSettings


class DatabaseSettings(BaseSettings):
    """Local PostgreSQL database settings for policies and rules"""

    host: str = Field(default="localhost", env="UFLOW_DB_HOST")
    port: int = Field(default=5432, env="UFLOW_DB_PORT")
    name: str = Field(default="uflow_db", env="UFLOW_DB_NAME")
    user: str = Field(default="uflow_user", env="UFLOW_DB_USER")
    password: str = Field(default="uflow_password", env="UFLOW_DB_PASSWORD")

    @property
    def url(self) -> str:
        return f"postgresql://{self.user}:{self.password}@{self.host}:{self.port}/{self.name}"

    @validator("password")
    def validate_password_strength(cls, v, values):
        """Validate password strength in production"""
        if os.getenv("ENVIRONMENT") == "production":
            if len(v) < 12:
                raise ValueError(
                    "Database password must be at least 12 characters long in production"
                )
            if not re.search(r"[A-Z]", v):
                raise ValueError(
                    "Database password must contain at least one uppercase letter in production"
                )
            if not re.search(r"[a-z]", v):
                raise ValueError(
                    "Database password must contain at least one lowercase letter in production"
                )
            if not re.search(r"\d", v):
                raise ValueError(
                    "Database password must contain at least one digit in production"
                )
            if not re.search(r'[!@#$%^&*(),.?":{}|<>]', v):
                raise ValueError(
                    "Database password must contain at least one special character in production"
                )
        return v


class ExternalDatabaseSettings(BaseSettings):
    """External database settings for transactions (read-only)"""

    host: Optional[str] = Field(default=None, env="EXTERNAL_DB_HOST")
    port: int = Field(default=5432, env="EXTERNAL_DB_PORT")
    name: Optional[str] = Field(default=None, env="EXTERNAL_DB_NAME")
    user: Optional[str] = Field(default=None, env="EXTERNAL_DB_USER")
    password: Optional[str] = Field(default=None, env="EXTERNAL_DB_PASSWORD")
    driver: str = Field(default="postgresql", env="EXTERNAL_DB_DRIVER")

    @property
    def url(self) -> Optional[str]:
        if not all([self.host, self.name, self.user, self.password]):
            return None
        return f"{self.driver}://{self.user}:{self.password}@{self.host}:{self.port}/{self.name}"

    @validator("password")
    def validate_password_strength(cls, v, values):
        """Validate password strength in production"""
        if v and os.getenv("ENVIRONMENT") == "production":
            if len(v) < 12:
                raise ValueError(
                    "External database password must be at least 12 characters long in production"
                )
            if not re.search(r"[A-Z]", v):
                raise ValueError(
                    "External database password must contain at least one uppercase letter in production"
                )
            if not re.search(r"[a-z]", v):
                raise ValueError(
                    "External database password must contain at least one lowercase letter in production"
                )
            if not re.search(r"\d", v):
                raise ValueError(
                    "External database password must contain at least one digit in production"
                )
            if not re.search(r'[!@#$%^&*(),.?":{}|<>]', v):
                raise ValueError(
                    "External database password must contain at least one special character in production"
                )
        return v


class RedisSettings(BaseSettings):
    """Redis configuration for caching and token storage"""

    host: str = Field(default="localhost", env="REDIS_HOST")
    port: int = Field(default=6379, env="REDIS_PORT")
    password: Optional[str] = Field(default=None, env="REDIS_PASSWORD")
    db: int = Field(default=0, env="REDIS_DB")
    max_connections: int = Field(default=20, env="REDIS_MAX_CONNECTIONS")
    socket_timeout: int = Field(default=30, env="REDIS_SOCKET_TIMEOUT")

    @property
    def url(self) -> str:
        if self.password:
            return f"redis://:{self.password}@{self.host}:{self.port}/{self.db}"
        return f"redis://{self.host}:{self.port}/{self.db}"


class QuickBooksSettings(BaseSettings):
    """QuickBooks OAuth2 configuration"""

    client_id: Optional[str] = Field(default=None, env="QUICKBOOKS_CLIENT_ID")
    client_secret: Optional[str] = Field(default=None, env="QUICKBOOKS_CLIENT_SECRET")
    redirect_uri: str = Field(
        default="http://10.1.1.129/api/invoicing/oauth/callback",
        env="QUICKBOOKS_REDIRECT_URI",
    )
    environment: str = Field(default="sandbox", env="QUICKBOOKS_ENVIRONMENT")
    scope: str = Field(
        default="com.intuit.quickbooks.accounting", env="QUICKBOOKS_SCOPE"
    )

    # API Configuration
    base_url: str = Field(
        default="https://sandbox-quickbooks.api.intuit.com", env="QUICKBOOKS_BASE_URL"
    )
    discovery_document_url: str = Field(
        default="https://appcenter.intuit.com/api/v1/OpenID_sandbox",
        env="QUICKBOOKS_DISCOVERY_URL",
    )

    # OAuth2 Configuration
    state_ttl: int = Field(default=600, env="QUICKBOOKS_STATE_TTL")
    token_encryption_enabled: bool = Field(
        default=True, env="QUICKBOOKS_TOKEN_ENCRYPTION_ENABLED"
    )
    auto_refresh_enabled: bool = Field(
        default=True, env="QUICKBOOKS_AUTO_REFRESH_ENABLED"
    )
    refresh_threshold_minutes: int = Field(
        default=10, env="QUICKBOOKS_REFRESH_THRESHOLD_MINUTES"
    )

    # Token Management Configuration
    access_token_ttl: int = Field(default=3600, env="QUICKBOOKS_ACCESS_TOKEN_TTL")
    refresh_token_ttl: int = Field(default=8726400, env="QUICKBOOKS_REFRESH_TOKEN_TTL")
    max_retry_attempts: int = Field(default=3, env="QUICKBOOKS_MAX_RETRY_ATTEMPTS")
    retry_delay: int = Field(default=5, env="QUICKBOOKS_RETRY_DELAY")

    # Rate limiting
    requests_per_minute: int = Field(default=100, env="QUICKBOOKS_RATE_LIMIT")
    rate_limit_window: int = Field(default=60, env="QUICKBOOKS_RATE_LIMIT_WINDOW")
    rate_limit_burst: int = Field(default=10, env="QUICKBOOKS_RATE_LIMIT_BURST")
    rate_limit_storage: str = Field(
        default="redis", env="QUICKBOOKS_RATE_LIMIT_STORAGE"
    )

    # API Configuration
    request_timeout: int = Field(default=30, env="QUICKBOOKS_REQUEST_TIMEOUT")
    health_check_enabled: bool = Field(
        default=True, env="QUICKBOOKS_HEALTH_CHECK_ENABLED"
    )
    metrics_enabled: bool = Field(default=True, env="QUICKBOOKS_METRICS_ENABLED")

    @validator("environment")
    def validate_environment(cls, v):
        if v not in ["development", "sandbox", "production"]:
            raise ValueError(
                "Environment must be one of: development, sandbox, production"
            )
        return v

    @validator("base_url")
    def set_base_url_by_environment(cls, v, values):
        env = values.get("environment", "sandbox")
        if env == "production":
            return "https://quickbooks.api.intuit.com"
        return "https://sandbox-quickbooks.api.intuit.com"

    @validator("redirect_uri")
    def validate_redirect_uri(cls, v, values):
        """Validate redirect URI format and security"""
        if not v:
            raise ValueError("QuickBooks redirect URI is required")

        # Check for HTTPS in production
        if os.getenv("ENVIRONMENT") == "production" and not v.startswith("https://"):
            raise ValueError("QuickBooks redirect URI must use HTTPS in production")

        # Validate URI format
        if not re.match(r"^https?://[^\s/$.?#].[^\s]*$", v):
            raise ValueError("Invalid QuickBooks redirect URI format")

        return v

    @root_validator(skip_on_failure=True)
    def validate_quickbooks_config(cls, values):
        """Validate QuickBooks configuration completeness"""
        environment = os.getenv("ENVIRONMENT", "development")

        if environment in ["staging", "production"]:
            if not values.get("client_id"):
                raise ValueError(
                    "QuickBooks client ID is required in staging/production"
                )
            if not values.get("client_secret"):
                raise ValueError(
                    "QuickBooks client secret is required in staging/production"
                )

        return values


class LLMSettings(BaseSettings):
    """LLM service configuration for MCP formula interpretation"""

    service_url: str = Field(
        default="http://monolith:8000/api/v1/llm/interpret", env="LLM_SERVICE_URL"
    )
    api_key: Optional[str] = Field(default=None, env="LLM_API_KEY")
    timeout: int = Field(default=30, env="LLM_TIMEOUT")
    max_retries: int = Field(default=3, env="LLM_MAX_RETRIES")

    # vLLM specific configuration
    vllm_model: str = Field(default="meta-llama/Llama-2-7b-chat-hf", env="VLLM_MODEL")
    vllm_max_tokens: int = Field(default=2048, env="VLLM_MAX_TOKENS")
    vllm_temperature: float = Field(default=0.1, env="VLLM_TEMPERATURE")

    # Confidence thresholds
    min_confidence_score: float = Field(default=0.8, env="LLM_MIN_CONFIDENCE")
    validation_threshold: float = Field(default=0.9, env="LLM_VALIDATION_THRESHOLD")

    @validator("service_url")
    def validate_service_url(cls, v):
        """Validate LLM service URL format"""
        if not v:
            raise ValueError("LLM service URL is required")

        # Check for HTTPS in production
        if os.getenv("ENVIRONMENT") == "production" and not v.startswith("https://"):
            raise ValueError("LLM service URL must use HTTPS in production")

        return v

    @root_validator(skip_on_failure=True)
    def validate_llm_config(cls, values):
        """Validate LLM configuration completeness"""
        environment = os.getenv("ENVIRONMENT", "development")

        if environment in ["staging", "production"]:
            if not values.get("api_key"):
                raise ValueError("LLM API key is required in staging/production")

        return values


class SecuritySettings(BaseSettings):
    """Security and authentication settings"""

    secret_key: Optional[str] = Field(
        default="dev_secret_key_change_in_production", env="SECRET_KEY"
    )
    algorithm: str = Field(default="HS256", env="JWT_ALGORITHM")
    access_token_expire_minutes: int = Field(
        default=30, env="ACCESS_TOKEN_EXPIRE_MINUTES"
    )
    refresh_token_expire_days: int = Field(default=7, env="REFRESH_TOKEN_EXPIRE_DAYS")

    # Encryption settings
    encryption_key: Optional[str] = Field(default=None, env="ENCRYPTION_KEY")

    # CORS settings
    cors_origins: str = Field(
        default="http://localhost:3000,http://10.1.1.129", env="CORS_ORIGINS"
    )

    @property
    def cors_origins_list(self) -> list:
        """Get CORS origins as a list"""
        if isinstance(self.cors_origins, str):
            return [origin.strip() for origin in self.cors_origins.split(",")]
        return self.cors_origins

    @validator("secret_key")
    def validate_secret_key(cls, v):
        """Validate secret key strength in production"""
        if os.getenv("ENVIRONMENT") == "production":
            if not v or len(v) < 32:
                raise ValueError(
                    "Secret key must be at least 32 characters long in production"
                )
            if v == "dev_secret_key_change_in_production":
                raise ValueError("Default secret key cannot be used in production")

        return v

    @validator("encryption_key")
    def validate_encryption_key(cls, v):
        """Validate encryption key in production"""
        if os.getenv("ENVIRONMENT") == "production":
            if not v:
                raise ValueError("Encryption key is required in production")
            if len(v) != 32:
                raise ValueError(
                    "Encryption key must be exactly 32 characters long for AES-256"
                )

        return v

    @validator("cors_origins")
    def validate_cors_origins(cls, v):
        """Validate CORS origins in production"""
        if os.getenv("ENVIRONMENT") == "production":
            if not v:
                raise ValueError(
                    "At least one CORS origin must be specified in production"
                )

            origins = v.split(",") if isinstance(v, str) else v
            for origin in origins:
                origin = origin.strip()
                if not origin.startswith("https://"):
                    raise ValueError(
                        f"CORS origin must use HTTPS in production: {origin}"
                    )

        return v


class ApplicationSettings(BaseSettings):
    """General application settings"""

    app_name: str = Field(default="UFlow Invoicing System", env="APP_NAME")
    app_version: str = Field(default="1.0.0", env="APP_VERSION")
    debug: bool = Field(default=False, env="DEBUG")
    environment: str = Field(default="development", env="ENVIRONMENT")

    # API settings
    api_prefix: str = Field(default="/api/v1", env="API_PREFIX")
    docs_url: str = Field(default="/docs", env="DOCS_URL")
    redoc_url: str = Field(default="/redoc", env="REDOC_URL")

    # Logging
    log_level: str = Field(default="INFO", env="LOG_LEVEL")
    log_format: str = Field(
        default="%(asctime)s - %(name)s - %(levelname)s - %(message)s", env="LOG_FORMAT"
    )

    # Processing settings
    batch_size: int = Field(default=100, env="BATCH_SIZE")
    max_workers: int = Field(default=4, env="MAX_WORKERS")
    processing_timeout: int = Field(default=300, env="PROCESSING_TIMEOUT")

    @validator("environment")
    def validate_environment(cls, v):
        if v not in ["development", "staging", "production"]:
            raise ValueError(
                "Environment must be one of: development, staging, production"
            )
        return v

    @validator("debug")
    def validate_debug_mode(cls, v, values):
        """Ensure debug mode is disabled in production"""
        environment = values.get("environment", "development")
        if environment == "production" and v:
            raise ValueError("Debug mode cannot be enabled in production")
        return v

    @validator("log_level")
    def validate_log_level(cls, v):
        """Validate log level"""
        valid_levels = ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]
        if v.upper() not in valid_levels:
            raise ValueError(f"Log level must be one of: {', '.join(valid_levels)}")
        return v.upper()


class MonitoringSettings(BaseSettings):
    """Monitoring and alerting configuration"""

    enable_metrics: bool = Field(default=True, env="ENABLE_METRICS")
    metrics_port: int = Field(default=8001, env="METRICS_PORT")

    # Health check settings
    health_check_interval: int = Field(default=30, env="HEALTH_CHECK_INTERVAL")

    # Alert thresholds
    error_rate_threshold: float = Field(default=0.05, env="ERROR_RATE_THRESHOLD")
    latency_threshold: int = Field(default=30, env="LATENCY_THRESHOLD")
    memory_threshold: float = Field(default=0.8, env="MEMORY_THRESHOLD")

    # Backup settings
    backup_enabled: bool = Field(default=True, env="BACKUP_ENABLED")
    backup_interval_hours: int = Field(default=24, env="BACKUP_INTERVAL_HOURS")
    backup_retention_days: int = Field(default=30, env="BACKUP_RETENTION_DAYS")

    @validator("error_rate_threshold")
    def validate_error_rate_threshold(cls, v):
        """Validate error rate threshold"""
        if not 0 <= v <= 1:
            raise ValueError("Error rate threshold must be between 0 and 1")
        return v

    @validator("memory_threshold")
    def validate_memory_threshold(cls, v):
        """Validate memory threshold"""
        if not 0 <= v <= 1:
            raise ValueError("Memory threshold must be between 0 and 1")
        return v


class Settings(BaseSettings):
    """Main settings class that combines all configuration sections"""

    # Database configurations
    database: DatabaseSettings = DatabaseSettings()
    external_database: ExternalDatabaseSettings = ExternalDatabaseSettings()

    # Service configurations
    redis: RedisSettings = RedisSettings()
    quickbooks: QuickBooksSettings = QuickBooksSettings()
    llm: LLMSettings = LLMSettings()

    # Application configurations
    security: SecuritySettings = SecuritySettings()
    app: ApplicationSettings = ApplicationSettings()
    monitoring: MonitoringSettings = MonitoringSettings()

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = False
        extra = "ignore"

    @root_validator(skip_on_failure=True)
    def validate_production_readiness(cls, values):
        """Validate production readiness across all settings"""
        environment = os.getenv("ENVIRONMENT", "development")

        if environment == "production":
            # Check for required configurations
            errors = []

            # Database validations
            if not values.get("database", {}).get("password"):
                errors.append("Database password is required in production")

            if not values.get("external_database", {}).get("host"):
                errors.append("External database host is required in production")

            # Security validations
            if not values.get("security", {}).get("secret_key"):
                errors.append("Secret key is required in production")

            if not values.get("security", {}).get("encryption_key"):
                errors.append("Encryption key is required in production")

            # Service validations
            if not values.get("quickbooks", {}).get("client_id"):
                errors.append("QuickBooks client ID is required in production")

            if not values.get("llm", {}).get("api_key"):
                errors.append("LLM API key is required in production")

            if errors:
                raise ValueError(
                    f"Production configuration validation failed: {'; '.join(errors)}"
                )

        return values

    def _get_production_readiness_errors(self) -> List[str]:
        """Validate production readiness and return list of errors"""
        errors = []
        environment = os.getenv("ENVIRONMENT", "development")

        if environment == "production":
            # Database validations
            if not self.database.password:
                errors.append("Database password is required in production")

            if not self.external_database.host:
                errors.append("External database host is required in production")

            # Security validations
            if not self.security.secret_key:
                errors.append("Secret key is required in production")

            if not self.security.encryption_key:
                errors.append("Encryption key is required in production")

            if self.app.debug:
                errors.append("Debug mode cannot be enabled in production")

            # Service validations
            if not self.quickbooks.client_id:
                errors.append("QuickBooks client ID is required in production")

            if not self.llm.api_key:
                errors.append("LLM API key is required in production")

        return errors

    def is_production_ready(self) -> bool:
        """Check if configuration is production ready"""
        return len(self.validate_production_readiness()) == 0

    def get_validation_errors(self) -> List[str]:
        """Get list of configuration validation errors"""
        return self._get_production_readiness_errors()

    def get_database_url(self, external: bool = False) -> Optional[str]:
        """Get database URL for local or external database"""
        if external:
            return self.external_database.url
        return self.database.url

    def get_redis_url(self) -> str:
        """Get Redis connection URL"""
        return self.redis.url

    def is_production(self) -> bool:
        """Check if running in production environment"""
        return self.app.environment == "production"

    def is_debug(self) -> bool:
        """Check if debug mode is enabled"""
        return self.app.debug or self.app.environment == "development"

    def get_quickbooks_config(self) -> Dict[str, Any]:
        """Get QuickBooks configuration as dictionary"""
        return {
            "client_id": self.quickbooks.client_id,
            "client_secret": self.quickbooks.client_secret,
            "redirect_uri": self.quickbooks.redirect_uri,
            "environment": self.quickbooks.environment,
            "scope": self.quickbooks.scope,
            "base_url": self.quickbooks.base_url,
            "discovery_document_url": self.quickbooks.discovery_document_url,
            "state_ttl": self.quickbooks.state_ttl,
            "token_encryption_enabled": self.quickbooks.token_encryption_enabled,
            "auto_refresh_enabled": self.quickbooks.auto_refresh_enabled,
            "refresh_threshold_minutes": self.quickbooks.refresh_threshold_minutes,
            "access_token_ttl": self.quickbooks.access_token_ttl,
            "refresh_token_ttl": self.quickbooks.refresh_token_ttl,
            "max_retry_attempts": self.quickbooks.max_retry_attempts,
            "retry_delay": self.quickbooks.retry_delay,
            "requests_per_minute": self.quickbooks.requests_per_minute,
            "rate_limit_window": self.quickbooks.rate_limit_window,
            "rate_limit_burst": self.quickbooks.rate_limit_burst,
            "rate_limit_storage": self.quickbooks.rate_limit_storage,
            "request_timeout": self.quickbooks.request_timeout,
            "health_check_enabled": self.quickbooks.health_check_enabled,
            "metrics_enabled": self.quickbooks.metrics_enabled,
        }

    def get_llm_config(self) -> Dict[str, Any]:
        """Get LLM service configuration as dictionary"""
        return {
            "service_url": self.llm.service_url,
            "api_key": self.llm.api_key,
            "timeout": self.llm.timeout,
            "max_retries": self.llm.max_retries,
            "vllm_model": self.llm.vllm_model,
            "vllm_max_tokens": self.llm.vllm_max_tokens,
            "vllm_temperature": self.llm.vllm_temperature,
            "min_confidence_score": self.llm.min_confidence_score,
            "validation_threshold": self.llm.validation_threshold,
        }


# Global settings instance
settings = Settings()


# Utility functions for common configuration tasks
def get_database_url(external: bool = False) -> Optional[str]:
    """Get database URL"""
    return settings.get_database_url(external=external)


def get_redis_url() -> str:
    """Get Redis URL"""
    return settings.get_redis_url()


def get_quickbooks_config() -> Dict[str, Any]:
    """Get QuickBooks configuration"""
    return settings.get_quickbooks_config()


def get_llm_config() -> Dict[str, Any]:
    """Get LLM configuration"""
    return settings.get_llm_config()


def is_production() -> bool:
    """Check if running in production"""
    return settings.is_production()


def is_debug() -> bool:
    """Check if debug mode is enabled"""
    return settings.is_debug()


def validate_production_readiness() -> List[str]:
    """Validate production readiness and return list of errors"""
    return settings.validate_production_readiness()


def is_production_ready() -> bool:
    """Check if configuration is production ready"""
    return settings.is_production_ready()


def get_validation_errors() -> List[str]:
    """Get list of configuration validation errors"""
    return settings.get_validation_errors()
