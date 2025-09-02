"""
Configuración centralizada para QBStandalone
"""

import os
from typing import Any, Dict

from dotenv import load_dotenv

# Cargar variables de entorno
load_dotenv()

# QuickBooks Configuration - NO HARDCODED CREDENTIALS!
QUICKBOOKS_CONFIG = {
    "client_id": os.getenv("QUICKBOOKS_CLIENT_ID"),
    "client_secret": os.getenv("QUICKBOOKS_CLIENT_SECRET"),
    "environment": os.getenv("QUICKBOOKS_ENVIRONMENT", "development"),
    "redirect_uri": os.getenv(
        "QUICKBOOKS_REDIRECT_URI", "http://localhost:8000/quickbooks/callback"
    ),
    "base_url": "https://sandbox-accounts.platform.intuit.com"
    if os.getenv("QUICKBOOKS_ENVIRONMENT") == "development"
    else "https://accounts.platform.intuit.com",
    "api_base_url": "https://sandbox-quickbooks.api.intuit.com"
    if os.getenv("QUICKBOOKS_ENVIRONMENT") == "development"
    else "https://quickbooks.api.intuit.com",
}

# Validation for required credentials
if not QUICKBOOKS_CONFIG.get("client_id") or not QUICKBOOKS_CONFIG.get("client_secret"):
    raise ValueError("QUICKBOOKS_CLIENT_ID and QUICKBOOKS_CLIENT_SECRET environment variables are required")

# Base de Datos Remota Configuration
REMOTE_DB_CONFIG = {
    "host": os.getenv("REMOTE_DB_HOST", "tu_servidor_remoto.com"),
    "port": int(os.getenv("REMOTE_DB_PORT", "5432")),
    "database": os.getenv("REMOTE_DB_NAME", "nombre_bd_remota"),
    "user": os.getenv("REMOTE_DB_USER", "usuario_remoto"),
    "password": os.getenv("REMOTE_DB_PASSWORD", "password_remoto"),
}

# Base de Datos Local Configuration
LOCAL_DB_CONFIG = {
    "host": os.getenv("LOCAL_DB_HOST", "localhost"),
    "port": int(os.getenv("LOCAL_DB_PORT", "5432")),
    "database": os.getenv("LOCAL_DB_NAME", "uflow_db"),
    "user": os.getenv("LOCAL_DB_USER", "uflow_user"),
    "password": os.getenv("LOCAL_DB_PASSWORD", "uflow_password"),
}

# MCP Service Configuration
MCP_CONFIG = {
    "service_url": os.getenv("MCP_SERVICE_URL", "http://localhost:44097"),
    "model": os.getenv("MCP_MODEL", "deepseek-coder"),
    "timeout": int(os.getenv("MCP_TIMEOUT", "30")),
    "max_retries": int(os.getenv("MCP_MAX_RETRIES", "3")),
}

# Processing Configuration
PROCESSING_CONFIG = {
    "batch_size": int(os.getenv("BATCH_SIZE", "1000")),
    "max_concurrent_entities": int(os.getenv("MAX_CONCURRENT_ENTITIES", "5")),
    "default_period_days": int(os.getenv("DEFAULT_PERIOD_DAYS", "30")),
    "retry_attempts": int(os.getenv("RETRY_ATTEMPTS", "3")),
    "retry_delay": int(os.getenv("RETRY_DELAY", "5")),
}

# Logging Configuration
LOGGING_CONFIG = {
    "level": os.getenv("LOG_LEVEL", "INFO"),
    "format": "%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    "file": os.getenv("LOG_FILE", "/var/log/qbstandalone/processing.log"),
    "max_size": int(os.getenv("LOG_MAX_SIZE", "10485760")),  # 10MB
    "backup_count": int(os.getenv("LOG_BACKUP_COUNT", "5")),
}

# Paths Configuration
PATHS_CONFIG = {
    "base_dir": os.path.dirname(os.path.abspath(__file__)),
    "logs_dir": os.getenv("LOGS_DIR", "/var/log/qbstandalone"),
    "temp_dir": os.getenv("TEMP_DIR", "/tmp/qbstandalone"),
    "backup_dir": os.getenv("BACKUP_DIR", "/var/backups/qbstandalone"),
}


def get_database_url(config: Dict[str, Any]) -> str:
    """Genera URL de conexión para PostgreSQL"""
    return f"postgresql://{config['user']}:{config['password']}@{config['host']}:{config['port']}/{config['database']}"


def validate_config() -> bool:
    """Valida que todas las configuraciones requeridas estén presentes"""
    required_configs = [
        ("QUICKBOOKS", QUICKBOOKS_CONFIG, ["client_id", "client_secret"]),
        ("REMOTE_DB", REMOTE_DB_CONFIG, ["host", "database", "user", "password"]),
        ("LOCAL_DB", LOCAL_DB_CONFIG, ["host", "database", "user", "password"]),
        ("MCP", MCP_CONFIG, ["service_url"]),
    ]

    for config_name, config_dict, required_keys in required_configs:
        for key in required_keys:
            if not config_dict.get(key):
                print(f"ERROR: Missing required configuration {config_name}.{key}")
                return False

    return True


def print_config_summary():
    """Imprime un resumen de la configuración (sin contraseñas)"""
    print("=== QBStandalone Configuration Summary ===")
    print(f"QuickBooks Environment: {QUICKBOOKS_CONFIG['environment']}")
    print(f"Remote DB Host: {REMOTE_DB_CONFIG['host']}:{REMOTE_DB_CONFIG['port']}")
    print(f"Local DB Host: {LOCAL_DB_CONFIG['host']}:{LOCAL_DB_CONFIG['port']}")
    print(f"MCP Service: {MCP_CONFIG['service_url']}")
    print(f"Processing Batch Size: {PROCESSING_CONFIG['batch_size']}")
    print(f"Log Level: {LOGGING_CONFIG['level']}")
    print("==========================================")


if __name__ == "__main__":
    if validate_config():
        print("✅ Configuration validation passed")
        print_config_summary()
    else:
        print("❌ Configuration validation failed")
        exit(1)
