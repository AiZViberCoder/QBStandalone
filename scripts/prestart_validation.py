#!/usr/bin/env python3
"""
Pre-startup configuration validation script for QBStandalone.

This script performs comprehensive validation of the application configuration
before the main application starts. It can be run independently or integrated
into the application startup process.

Usage:
    python scripts/prestart_validation.py [--level basic|full|production] [--output json|text]
    python scripts/prestart_validation.py --help

Exit codes:
    0 - All validations passed
    1 - Validation errors found
    2 - Critical errors that prevent startup
"""

import argparse
import json
import logging
import os
import socket
import sys
import time
from pathlib import Path
from typing import Any, Dict, Optional

# Add the parent directory to the path to import app modules
sys.path.insert(0, str(Path(__file__).parent.parent))

# Cargar variables de entorno desde .env si existe
env_file = Path(".env")
if env_file.exists():
    from dotenv import load_dotenv

    load_dotenv(env_file)

try:
    from app.config.settings import (
        is_production_ready,
        settings,
        validate_production_readiness,
    )
    from app.database.connection import get_database_status

    SETTINGS_AVAILABLE = True
except ImportError as e:
    print(f"Warning: Could not import app settings: {e}")
    SETTINGS_AVAILABLE = False

try:
    import psutil

    PSUTIL_AVAILABLE = True
except ImportError:
    PSUTIL_AVAILABLE = False

try:
    import redis

    REDIS_AVAILABLE = True
except ImportError:
    REDIS_AVAILABLE = False

try:
    import requests

    REQUESTS_AVAILABLE = True
except ImportError:
    REQUESTS_AVAILABLE = False


class ValidationError(Exception):
    """Custom exception for validation errors"""

    pass


class CriticalValidationError(Exception):
    """Custom exception for critical validation errors that prevent startup"""

    pass


class PrestartValidator:
    """Comprehensive pre-startup configuration validator"""

    def __init__(
        self, validation_level: str = "production", output_format: str = "text"
    ):
        self.validation_level = validation_level
        self.output_format = output_format

        # Load environment variables from .env file
        # env_file = Path(".env")
        # if env_file.exists():
        #     from dotenv import load_dotenv
        #     load_dotenv(env_file)
        self.results = {
            "timestamp": time.time(),
            "validation_level": validation_level,
            "checks": {},
            "summary": {
                "total_checks": 0,
                "passed": 0,
                "warnings": 0,
                "errors": 0,
                "critical_errors": 0,
            },
        }

        # Setup logging
        self.setup_logging()

    def setup_logging(self):
        """Setup logging configuration"""
        # Create logs directory if it doesn't exist
        logs_dir = Path("logs")
        logs_dir.mkdir(exist_ok=True)

        logging.basicConfig(
            level=logging.INFO,
            format="%(asctime)s - %(levelname)s - %(message)s",
            handlers=[
                logging.StreamHandler(sys.stdout),
                logging.FileHandler("logs/prestart_validation.log"),
            ],
        )
        self.logger = logging.getLogger(__name__)

    def add_result(
        self, check_name: str, status: str, message: str, details: Optional[Dict] = None
    ):
        """Add a validation result"""
        self.results["checks"][check_name] = {
            "status": status,
            "message": message,
            "details": details or {},
        }

        self.results["summary"]["total_checks"] += 1

        if status == "passed":
            self.results["summary"]["passed"] += 1
        elif status == "warning":
            self.results["summary"]["warnings"] += 1
        elif status == "error":
            self.results["summary"]["errors"] += 1
        elif status == "critical":
            self.results["summary"]["critical_errors"] += 1

    def validate_environment_variables(self) -> None:
        """Validate required environment variables"""
        self.logger.info("Validating environment variables...")

        required_vars = [
            "UFLOW_DB_PASSWORD",
            "SECRET_KEY",
            "ENCRYPTION_KEY",
            "CORS_ORIGINS",
        ]

        optional_vars = [
            "QUICKBOOKS_CLIENT_ID",
            "QUICKBOOKS_CLIENT_SECRET",
            "LLM_SERVICE_URL",
            "LLM_API_KEY",
        ]

        missing_required = []
        missing_optional = []

        for var in required_vars:
            if not os.getenv(var):
                missing_required.append(var)

        for var in optional_vars:
            if not os.getenv(var):
                missing_optional.append(var)

        if missing_required:
            self.add_result(
                "environment_variables",
                "critical",
                f"Missing required environment variables: {', '.join(missing_required)}",
                {
                    "missing_required": missing_required,
                    "missing_optional": missing_optional,
                },
            )
        elif missing_optional:
            self.add_result(
                "environment_variables",
                "warning",
                f"Missing optional environment variables: {', '.join(missing_optional)}",
                {
                    "missing_required": missing_required,
                    "missing_optional": missing_optional,
                },
            )
        else:
            self.add_result(
                "environment_variables",
                "passed",
                "All environment variables are present",
                {
                    "missing_required": missing_required,
                    "missing_optional": missing_optional,
                },
            )

    def validate_file_system(self) -> None:
        """Validate file system permissions and required directories"""
        self.logger.info("Validating file system...")

        required_dirs = ["logs", "backups"]
        missing_dirs = []
        permission_issues = []

        for dir_name in required_dirs:
            dir_path = Path(dir_name)
            if not dir_path.exists():
                try:
                    dir_path.mkdir(parents=True, exist_ok=True)
                    self.logger.info(f"Created directory: {dir_name}")
                except Exception as e:
                    missing_dirs.append(f"{dir_name} (creation failed: {e})")
                    continue

            if not os.access(dir_path, os.W_OK):
                permission_issues.append(dir_name)

        if missing_dirs:
            self.add_result(
                "file_system",
                "critical",
                f"Cannot create required directories: {', '.join(missing_dirs)}",
                {"missing_dirs": missing_dirs, "permission_issues": permission_issues},
            )
        elif permission_issues:
            self.add_result(
                "file_system",
                "critical",
                f"No write access to directories: {', '.join(permission_issues)}",
                {"missing_dirs": missing_dirs, "permission_issues": permission_issues},
            )
        else:
            self.add_result(
                "file_system",
                "passed",
                "File system permissions verified",
                {"missing_dirs": missing_dirs, "permission_issues": permission_issues},
            )

    def validate_system_resources(self) -> None:
        """Validate system resources"""
        self.logger.info("Validating system resources...")

        if not PSUTIL_AVAILABLE:
            self.add_result(
                "system_resources",
                "warning",
                "psutil not available - skipping system resource checks",
                {"psutil_available": False},
            )
            return

        try:
            # Check memory
            memory = psutil.virtual_memory()
            memory_ok = memory.available >= 512 * 1024 * 1024  # 512MB

            # Check disk space
            disk = psutil.disk_usage("/")
            disk_ok = disk.free >= 1 * 1024 * 1024 * 1024  # 1GB

            if not memory_ok and not disk_ok:
                self.add_result(
                    "system_resources",
                    "critical",
                    "Insufficient system resources",
                    {
                        "memory_available_mb": memory.available / 1024 / 1024,
                        "memory_required_mb": 512,
                        "disk_free_gb": disk.free / 1024 / 1024 / 1024,
                        "disk_required_gb": 1,
                    },
                )
            elif not memory_ok:
                self.add_result(
                    "system_resources",
                    "warning",
                    "Available memory is less than 512MB",
                    {
                        "memory_available_mb": memory.available / 1024 / 1024,
                        "memory_required_mb": 512,
                    },
                )
            elif not disk_ok:
                self.add_result(
                    "system_resources",
                    "warning",
                    "Available disk space is less than 1GB",
                    {
                        "disk_free_gb": disk.free / 1024 / 1024 / 1024,
                        "disk_required_gb": 1,
                    },
                )
            else:
                self.add_result(
                    "system_resources",
                    "passed",
                    "System resources are sufficient",
                    {
                        "memory_available_mb": memory.available / 1024 / 1024,
                        "disk_free_gb": disk.free / 1024 / 1024 / 1024,
                    },
                )

        except Exception as e:
            self.add_result(
                "system_resources",
                "error",
                f"System resource validation failed: {e}",
                {"error": str(e)},
            )

    def validate_network_connectivity(self) -> None:
        """Validate network connectivity"""
        self.logger.info("Validating network connectivity...")

        connectivity_tests = [
            ("DNS Resolution", lambda: socket.gethostbyname("google.com")),
            ("Localhost", lambda: socket.gethostbyname("localhost")),
        ]

        failed_tests = []

        for test_name, test_func in connectivity_tests:
            try:
                test_func()
            except Exception as e:
                failed_tests.append(f"{test_name}: {e}")

        if failed_tests:
            self.add_result(
                "network_connectivity",
                "warning",
                f"Network connectivity issues: {', '.join(failed_tests)}",
                {"failed_tests": failed_tests},
            )
        else:
            self.add_result(
                "network_connectivity",
                "passed",
                "Network connectivity verified",
                {"failed_tests": failed_tests},
            )

    def validate_database_connectivity(self) -> None:
        """Validate database connectivity"""
        self.logger.info("Validating database connectivity...")

        if not SETTINGS_AVAILABLE:
            self.add_result(
                "database_connectivity",
                "warning",
                "Settings not available - skipping database connectivity check",
                {"settings_available": False},
            )
            return

        try:
            # Test local database connectivity
            db_status = get_database_status()

            if db_status.get("local_database", {}).get("status") == "connected":
                self.add_result(
                    "database_connectivity",
                    "passed",
                    "Database connectivity verified",
                    {
                        "local_database": "connected",
                        "external_database": db_status.get("external_database", {}).get(
                            "status"
                        ),
                    },
                )
            else:
                self.add_result(
                    "database_connectivity",
                    "critical",
                    "Local database connection failed",
                    {
                        "local_database": db_status.get("local_database", {}).get(
                            "status"
                        )
                    },
                )

        except Exception as e:
            self.add_result(
                "database_connectivity",
                "error",
                f"Database connectivity validation failed: {e}",
                {"error": str(e)},
            )

    def validate_redis_connectivity(self) -> None:
        """Validate Redis connectivity"""
        self.logger.info("Validating Redis connectivity...")

        if not REDIS_AVAILABLE:
            self.add_result(
                "redis_connectivity",
                "warning",
                "Redis library not available - skipping Redis connectivity check",
                {"redis_available": False},
            )
            return

        if not SETTINGS_AVAILABLE:
            self.add_result(
                "redis_connectivity",
                "warning",
                "Settings not available - skipping Redis connectivity check",
                {"settings_available": False},
            )
            return

        try:
            import redis

            from app.config.settings import get_redis_url

            redis_url = get_redis_url()
            r = redis.from_url(redis_url, socket_connect_timeout=5, socket_timeout=5)
            r.ping()

            self.add_result(
                "redis_connectivity",
                "passed",
                "Redis connectivity verified",
                {"redis_url": redis_url},
            )

        except Exception as e:
            self.add_result(
                "redis_connectivity",
                "warning",
                f"Redis connectivity failed: {e}",
                {"error": str(e)},
            )

    def validate_external_services(self) -> None:
        """Validate external service connectivity"""
        self.logger.info("Validating external services...")

        if not REQUESTS_AVAILABLE:
            self.add_result(
                "external_services",
                "warning",
                "Requests library not available - skipping external service checks",
                {"requests_available": False},
            )
            return

        if not SETTINGS_AVAILABLE:
            self.add_result(
                "external_services",
                "warning",
                "Settings not available - skipping external service checks",
                {"settings_available": False},
            )
            return

        service_results = {}

        # Test LLM service if configured
        llm_url = os.getenv("LLM_SERVICE_URL")
        if llm_url:
            try:
                response = requests.get(f"{llm_url}/health", timeout=10)
                if response.status_code == 200:
                    service_results["llm_service"] = "available"
                else:
                    service_results["llm_service"] = (
                        f"unhealthy (status: {response.status_code})"
                    )
            except Exception as e:
                service_results["llm_service"] = f"unavailable ({e})"
        else:
            service_results["llm_service"] = "not_configured"

        # Test QuickBooks API if configured
        qb_client_id = os.getenv("QUICKBOOKS_CLIENT_ID")
        if qb_client_id:
            try:
                # Test QuickBooks discovery endpoint
                qb_env = os.getenv("QUICKBOOKS_ENVIRONMENT", "sandbox")
                if qb_env == "sandbox":
                    discovery_url = "https://appcenter.intuit.com/api/v1/OpenID_sandbox"
                else:
                    discovery_url = "https://appcenter.intuit.com/api/v1/OpenID"

                response = requests.get(discovery_url, timeout=10)
                if response.status_code == 200:
                    service_results["quickbooks_api"] = "available"
                else:
                    service_results["quickbooks_api"] = (
                        f"unhealthy (status: {response.status_code})"
                    )
            except Exception as e:
                service_results["quickbooks_api"] = f"unavailable ({e})"
        else:
            service_results["quickbooks_api"] = "not_configured"

        # Determine overall status
        unavailable_services = [
            k for k, v in service_results.items() if "unavailable" in v
        ]
        unhealthy_services = [k for k, v in service_results.items() if "unhealthy" in v]

        if unavailable_services:
            self.add_result(
                "external_services",
                "warning",
                f"Some external services are unavailable: {', '.join(unavailable_services)}",
                {"service_results": service_results},
            )
        elif unhealthy_services:
            self.add_result(
                "external_services",
                "warning",
                f"Some external services are unhealthy: {', '.join(unhealthy_services)}",
                {"service_results": service_results},
            )
        else:
            self.add_result(
                "external_services",
                "passed",
                "External services connectivity verified",
                {"service_results": service_results},
            )

    def validate_security_configuration(self) -> None:
        """Validate security configuration"""
        self.logger.info("Validating security configuration...")

        if not SETTINGS_AVAILABLE:
            self.add_result(
                "security_configuration",
                "warning",
                "Settings not available - skipping security configuration check",
                {"settings_available": False},
            )
            return

        security_issues = []

        # Check secret key strength
        secret_key = os.getenv("SECRET_KEY")
        if secret_key:
            if len(secret_key) < 32:
                security_issues.append(
                    "Secret key is too short (minimum 32 characters)"
                )
            if secret_key == "dev_secret_key_change_in_production":
                security_issues.append("Default secret key is being used")
        else:
            security_issues.append("Secret key is not set")

        # Check encryption key
        encryption_key = os.getenv("ENCRYPTION_KEY")
        if encryption_key:
            if len(encryption_key) != 32:
                security_issues.append("Encryption key must be exactly 32 characters")
        else:
            security_issues.append("Encryption key is not set")

        # Check debug mode
        debug_mode = os.getenv("DEBUG", "false").lower() == "true"
        if debug_mode:
            security_issues.append("Debug mode is enabled")

        # Check environment
        environment = os.getenv("ENVIRONMENT", "development")
        if environment == "production" and security_issues:
            self.add_result(
                "security_configuration",
                "critical",
                f"Security configuration issues in production: {'; '.join(security_issues)}",
                {"security_issues": security_issues, "environment": environment},
            )
        elif security_issues:
            self.add_result(
                "security_configuration",
                "warning",
                f"Security configuration issues: {'; '.join(security_issues)}",
                {"security_issues": security_issues, "environment": environment},
            )
        else:
            self.add_result(
                "security_configuration",
                "passed",
                "Security configuration is valid",
                {"security_issues": security_issues, "environment": environment},
            )

    def validate_application_settings(self) -> None:
        """Validate application settings using Pydantic models"""
        self.logger.info("Validating application settings...")

        if not SETTINGS_AVAILABLE:
            self.add_result(
                "application_settings",
                "warning",
                "Settings not available - skipping application settings validation",
                {"settings_available": False},
            )
            return

        try:
            # Validate settings using Pydantic
            validation_errors = validate_production_readiness()

            if validation_errors:
                self.add_result(
                    "application_settings",
                    "critical" if settings.is_production() else "warning",
                    f"Application settings validation failed: {'; '.join(validation_errors)}",
                    {"validation_errors": validation_errors},
                )
            else:
                self.add_result(
                    "application_settings",
                    "passed",
                    "Application settings validation passed",
                    {"validation_errors": validation_errors},
                )

        except Exception as e:
            self.add_result(
                "application_settings",
                "error",
                f"Application settings validation failed: {e}",
                {"error": str(e)},
            )

    def run_basic_validation(self) -> None:
        """Run basic validation checks"""
        self.logger.info("Running basic validation...")

        self.validate_environment_variables()
        self.validate_file_system()
        self.validate_system_resources()
        self.validate_network_connectivity()

    def run_full_validation(self) -> None:
        """Run full validation checks"""
        self.logger.info("Running full validation...")

        self.run_basic_validation()
        self.validate_database_connectivity()
        self.validate_redis_connectivity()
        self.validate_external_services()
        self.validate_security_configuration()

    def run_production_validation(self) -> None:
        """Run production validation checks"""
        self.logger.info("Running production validation...")

        self.run_full_validation()
        self.validate_application_settings()

    def run_validation(self) -> Dict[str, Any]:
        """Run validation based on the specified level"""
        self.logger.info(
            f"Starting pre-startup validation (level: {self.validation_level})"
        )

        if self.validation_level == "basic":
            self.run_basic_validation()
        elif self.validation_level == "full":
            self.run_full_validation()
        elif self.validation_level == "production":
            self.run_production_validation()
        else:
            raise ValueError(f"Invalid validation level: {self.validation_level}")

        self.logger.info("Pre-startup validation completed")
        return self.results

    def print_results(self) -> None:
        """Print validation results in the specified format"""
        if self.output_format == "json":
            print(json.dumps(self.results, indent=2))
        else:
            self.print_text_results()

    def print_text_results(self) -> None:
        """Print validation results in text format"""
        print("=" * 80)
        print("PRESTART VALIDATION RESULTS")
        print("=" * 80)
        print(
            f"Timestamp: {time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(self.results['timestamp']))}"
        )
        print(f"Validation Level: {self.results['validation_level']}")
        print()

        # Print check results
        for check_name, check_result in self.results["checks"].items():
            status = check_result["status"]
            message = check_result["message"]

            if status == "passed":
                print(f"✅ {check_name}: {message}")
            elif status == "warning":
                print(f"⚠️  {check_name}: {message}")
            elif status == "error":
                print(f"❌ {check_name}: {message}")
            elif status == "critical":
                print(f"🚨 {check_name}: {message}")

        print()

        # Print summary
        summary = self.results["summary"]
        print("SUMMARY:")
        print(f"  Total Checks: {summary['total_checks']}")
        print(f"  Passed: {summary['passed']}")
        print(f"  Warnings: {summary['warnings']}")
        print(f"  Errors: {summary['errors']}")
        print(f"  Critical Errors: {summary['critical_errors']}")

        print()

        if summary["critical_errors"] > 0:
            print("🚨 CRITICAL ERRORS FOUND - Application startup should be prevented")
            print("   Please fix the critical issues before starting the application.")
        elif summary["errors"] > 0:
            print("❌ ERRORS FOUND - Application may not function correctly")
            print("   Please review and fix the errors.")
        elif summary["warnings"] > 0:
            print("⚠️  WARNINGS FOUND - Application may have limited functionality")
            print("   Please review the warnings.")
        else:
            print("✅ ALL CHECKS PASSED - Application is ready to start")

        print("=" * 80)

    def get_exit_code(self) -> int:
        """Get the appropriate exit code based on validation results"""
        summary = self.results["summary"]

        if summary["critical_errors"] > 0:
            return 2  # Critical errors that prevent startup
        elif summary["errors"] > 0:
            return 1  # Validation errors found
        else:
            return 0  # All validations passed


def main():
    """Main entry point for the pre-startup validation script"""
    parser = argparse.ArgumentParser(
        description="Pre-startup configuration validation for QBStandalone",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python scripts/prestart_validation.py
  python scripts/prestart_validation.py --level basic
  python scripts/prestart_validation.py --level production --output json
  python scripts/prestart_validation.py --skip-validation
        """,
    )

    parser.add_argument(
        "--level",
        choices=["basic", "full", "production"],
        default="production",
        help="Validation level (default: production)",
    )

    parser.add_argument(
        "--output",
        choices=["text", "json"],
        default="text",
        help="Output format (default: text)",
    )

    parser.add_argument(
        "--skip-validation",
        action="store_true",
        help="Skip validation and return success (for development)",
    )

    args = parser.parse_args()

    # Check if validation should be skipped
    if (
        args.skip_validation
        or os.getenv("SKIP_PRESTART_VALIDATION", "").lower() == "true"
    ):
        print(
            "Validation skipped (--skip-validation flag or SKIP_PRESTART_VALIDATION env var)"
        )
        return 0

    try:
        # Create validator and run validation
        validator = PrestartValidator(
            validation_level=args.level, output_format=args.output
        )

        validator.run_validation()
        validator.print_results()

        return validator.get_exit_code()

    except KeyboardInterrupt:
        print("\nValidation interrupted by user")
        return 1
    except Exception as e:
        print(f"Validation failed with error: {e}")
        if args.output == "json":
            print(json.dumps({"error": str(e), "timestamp": time.time()}, indent=2))
        return 2


if __name__ == "__main__":
    sys.exit(main())
