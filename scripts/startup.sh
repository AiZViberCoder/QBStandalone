#!/bin/bash
# =============================================================================
# QBStandalone Startup Script
# =============================================================================
#
# This script orchestrates the pre-startup validation and application launch.
# It performs comprehensive validation before starting the main application
# and handles different deployment environments appropriately.
#
# Usage:
#   ./scripts/startup.sh [options]
#
# Options:
#   --skip-validation    Skip pre-startup validation
#   --dev                Run in development mode
#   --prod               Run in production mode
#   --help               Show this help message
#
# Environment Variables:
#   SKIP_PRESTART_VALIDATION    Skip validation if set to "true"
#   ENVIRONMENT                 Set deployment environment
#   DEBUG                       Enable debug mode
#   VALIDATION_LEVEL            Set validation level (basic|full|production)
#
# Exit Codes:
#   0 - Application started successfully
#   1 - Validation failed or application startup failed
#   2 - Critical errors that prevent startup
# =============================================================================

set -euo pipefail

# Script configuration
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
VALIDATION_SCRIPT="$SCRIPT_DIR/prestart_validation.py"
MAIN_SCRIPT="$PROJECT_ROOT/main.py"

# Default values
ENVIRONMENT="${ENVIRONMENT:-production}"
DEBUG="${DEBUG:-false}"
VALIDATION_LEVEL="${VALIDATION_LEVEL:-production}"
SKIP_VALIDATION="${SKIP_PRESTART_VALIDATION:-false}"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Logging functions
log_info() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

log_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

log_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Help function
show_help() {
    cat << EOF
QBStandalone Startup Script

Usage: $0 [options]

Options:
    --skip-validation    Skip pre-startup validation
    --dev                Run in development mode
    --prod               Run in production mode
    --validation-level   Set validation level (basic|full|production)
    --help               Show this help message

Environment Variables:
    SKIP_PRESTART_VALIDATION    Skip validation if set to "true"
    ENVIRONMENT                 Set deployment environment
    DEBUG                       Enable debug mode
    VALIDATION_LEVEL            Set validation level

Examples:
    $0 --dev
    $0 --prod --validation-level full
    $0 --skip-validation

EOF
}

# Parse command line arguments
while [[ $# -gt 0 ]]; do
    case $1 in
        --skip-validation)
            SKIP_VALIDATION="true"
            shift
            ;;
        --dev)
            ENVIRONMENT="development"
            DEBUG="true"
            VALIDATION_LEVEL="basic"
            shift
            ;;
        --prod)
            ENVIRONMENT="production"
            DEBUG="false"
            VALIDATION_LEVEL="production"
            shift
            ;;
        --validation-level)
            VALIDATION_LEVEL="$2"
            shift 2
            ;;
        --help)
            show_help
            exit 0
            ;;
        *)
            log_error "Unknown option: $1"
            show_help
            exit 1
            ;;
    esac
done

# Function to check if Python is available
check_python() {
    if ! command -v python3 &> /dev/null; then
        log_error "Python 3 is not installed or not in PATH"
        exit 1
    fi
    
    python_version=$(python3 --version 2>&1 | cut -d' ' -f2)
    log_info "Using Python version: $python_version"
}

# Function to check if required files exist
check_required_files() {
    local missing_files=()
    
    if [[ ! -f "$VALIDATION_SCRIPT" ]]; then
        missing_files+=("$VALIDATION_SCRIPT")
    fi
    
    if [[ ! -f "$MAIN_SCRIPT" ]]; then
        missing_files+=("$MAIN_SCRIPT")
    fi
    
    if [[ ${#missing_files[@]} -gt 0 ]]; then
        log_error "Missing required files:"
        for file in "${missing_files[@]}"; do
            log_error "  - $file"
        done
        exit 1
    fi
}

# Function to setup environment
setup_environment() {
    log_info "Setting up environment..."
    
    # Export environment variables
    export ENVIRONMENT="$ENVIRONMENT"
    export DEBUG="$DEBUG"
    export VALIDATION_LEVEL="$VALIDATION_LEVEL"
    export SKIP_PRESTART_VALIDATION="$SKIP_VALIDATION"
    
    # Create required directories
    mkdir -p "$PROJECT_ROOT/logs"
    mkdir -p "$PROJECT_ROOT/backups"
    
    log_info "Environment: $ENVIRONMENT"
    log_info "Debug mode: $DEBUG"
    log_info "Validation level: $VALIDATION_LEVEL"
    log_info "Skip validation: $SKIP_VALIDATION"
}

# Function to run pre-startup validation
run_validation() {
    if [[ "$SKIP_VALIDATION" == "true" ]]; then
        log_warning "Skipping pre-startup validation (SKIP_PRESTART_VALIDATION=true)"
        return 0
    fi
    
    log_info "Running pre-startup validation..."
    log_info "Validation level: $VALIDATION_LEVEL"
    
    # Change to project root directory
    cd "$PROJECT_ROOT"
    
    # Run validation script
    if python3 "$VALIDATION_SCRIPT" --level "$VALIDATION_LEVEL" --output text; then
        validation_exit_code=$?
    else
        validation_exit_code=$?
    fi
    
    case $validation_exit_code in
        0)
            log_success "Pre-startup validation passed"
            return 0
            ;;
        1)
            log_warning "Pre-startup validation completed with warnings/errors"
            if [[ "$ENVIRONMENT" == "production" ]]; then
                log_error "Validation errors found in production environment"
                return 1
            else
                log_warning "Continuing despite validation errors (non-production environment)"
                return 0
            fi
            ;;
        2)
            log_error "Critical validation errors found - preventing startup"
            return 1
            ;;
        *)
            log_error "Validation script failed with exit code: $validation_exit_code"
            return 1
            ;;
    esac
}

# Function to start the application
start_application() {
    log_info "Starting QBStandalone application..."
    
    # Change to project root directory
    cd "$PROJECT_ROOT"
    
    # Set additional environment variables for the application
    export PYTHONPATH="$PROJECT_ROOT:${PYTHONPATH:-}"
    
    # Start the application
    if [[ "$DEBUG" == "true" ]]; then
        log_info "Starting in debug mode..."
        exec python3 -m uvicorn main:app --host 0.0.0.0 --port 8000 --reload --log-level debug
    else
        log_info "Starting in production mode..."
        exec python3 -m uvicorn main:app --host 0.0.0.0 --port 8000 --workers 4 --log-level info
    fi
}

# Function to handle signals
setup_signal_handlers() {
    trap 'log_info "Received interrupt signal, shutting down..."; exit 0' INT TERM
}

# Main execution
main() {
    log_info "QBStandalone Startup Script"
    log_info "Project root: $PROJECT_ROOT"
    
    # Setup signal handlers
    setup_signal_handlers
    
    # Check prerequisites
    check_python
    check_required_files
    
    # Setup environment
    setup_environment
    
    # Run validation
    if ! run_validation; then
        log_error "Pre-startup validation failed"
        exit 1
    fi
    
    # Start application
    log_success "Starting application..."
    start_application
}

# Run main function
main "$@" 