"""
Alembic environment configuration for UFlow Invoicing System.

This module configures the Alembic migration environment, imports all SQLAlchemy
models, and sets up database connections for running migrations on the local
PostgreSQL database that stores client policies, interpreted rules, and policy templates.
"""

import logging
import sys
from logging.config import fileConfig
from pathlib import Path

from app.config.settings import settings
from app.database.base import Base

from sqlalchemy import engine_from_config, pool

from alembic import context

# Add the project root to Python path to enable imports
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

# Import all models to ensure they are registered with SQLAlchemy metadata

# This is the Alembic Config object, which provides access to the values within the .ini file in use.
config = context.config

# Interpret the config file for Python logging.
# This line sets up loggers basically.
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Set the SQLAlchemy URL from our settings
config.set_main_option("sqlalchemy.url", settings.database.url)

# Add your model's MetaData object here for 'autogenerate' support
target_metadata = Base.metadata

# Other values from the config, defined by the needs of env.py,
# can be acquired:
# my_important_option = config.get_main_option("my_important_option")
# ... etc.


def get_url():
    """
    Get database URL for migrations.

    Returns the database URL from application settings, allowing for
    environment-specific configuration.
    """
    return settings.database.url


def run_migrations_offline() -> None:
    """
    Run migrations in 'offline' mode.

    This configures the context with just a URL and not an Engine, though an
    Engine is acceptable here as well. By skipping the Engine creation we don't
    even need a DBAPI to be available.

    Calls to context.execute() here emit the given string to the script output.
    """
    url = get_url()
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
        compare_server_default=True,
        include_schemas=True,
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """
    Run migrations in 'online' mode.

    In this scenario we need to create an Engine and associate a connection
    with the context. This is the typical mode for running migrations from
    the command line or within application startup.
    """
    # Override the sqlalchemy.url with our settings
    configuration = config.get_section(config.config_ini_section)
    configuration["sqlalchemy.url"] = get_url()

    # Create engine with connection pooling optimized for migrations
    connectable = engine_from_config(
        configuration,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,  # Use NullPool for migrations to avoid connection issues
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
            compare_server_default=True,
            include_schemas=True,
            # Enable autogenerate features
            render_as_batch=True,  # For SQLite compatibility if needed
            # Include object filters if needed
            include_object=include_object,
        )

        with context.begin_transaction():
            context.run_migrations()


def include_object(object, name, type_, reflected, compare_to):
    """
    Filter function to determine which database objects to include in migrations.

    This function allows fine-grained control over which tables, indexes, and
    other database objects should be included in the migration process.

    Args:
        object: The database object (table, index, etc.)
        name: Name of the object
        type_: Type of object ('table', 'index', 'column', etc.)
        reflected: Whether the object was reflected from the database
        compare_to: The object being compared to (for diffs)

    Returns:
        bool: True if the object should be included in migrations
    """
    # Include all tables defined in our models
    if type_ == "table":
        # Only include tables that are defined in our metadata
        return name in target_metadata.tables

    # Include all other objects by default (indexes, constraints, etc.)
    return True


def get_schema_version():
    """
    Get the current schema version from the database.

    This can be useful for custom migration logic or validation.
    """
    try:
        from sqlalchemy import create_engine

        from alembic.runtime.migration import MigrationContext

        engine = create_engine(get_url())
        with engine.connect() as conn:
            migration_context = MigrationContext.configure(conn)
            return migration_context.get_current_revision()
    except Exception as e:
        logging.warning(f"Could not get schema version: {e}")
        return None


def validate_migration_environment():
    """
    Validate that the migration environment is properly configured.

    Performs checks to ensure:
    - Database connection is available
    - Required environment variables are set
    - Models are properly imported
    """
    try:
        # Check database connection
        from sqlalchemy import create_engine, text

        engine = create_engine(get_url())
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))

        # Check that models are imported and registered
        if not target_metadata.tables:
            raise RuntimeError(
                "No tables found in metadata. Ensure models are properly imported."
            )

        # Log successful validation
        table_names = list(target_metadata.tables.keys())
        logging.info(
            f"Migration environment validated. Found {len(table_names)} tables: {table_names}"
        )

    except Exception as e:
        logging.error(f"Migration environment validation failed: {e}")
        raise


# Run validation when the module is imported
try:
    validate_migration_environment()
except Exception as e:
    logging.warning(f"Migration environment validation warning: {e}")


# Determine which migration mode to run
if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
