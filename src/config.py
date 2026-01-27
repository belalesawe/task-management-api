"""
Application configuration management.

This module provides environment-based configuration loading, similar to
NestJS ConfigService. All configuration values are loaded from environment
variables with sensible defaults where appropriate.
"""

import os
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()


class Config:
    """
    Base configuration class.

    Configuration values are loaded from environment variables and can be
    overridden for different environments (development, testing, production).
    """

    # Flask environment
    ENV = os.getenv("FLASK_ENV", "production")
    DEBUG = ENV == "development"
    TESTING = False

    # Database configuration
    DB_HOST = os.getenv("DB_HOST", "localhost")
    DB_PORT = os.getenv("DB_PORT", "5432")
    DB_USERNAME = os.getenv("DB_USERNAME", "postgres")
    DB_PASSWORD = os.getenv("DB_PASSWORD", "postgres")
    DB_NAME = os.getenv("DB_NAME", "tasks")

    SQLALCHEMY_DATABASE_URI = (
        f"postgresql://{DB_USERNAME}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}"
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # JWT configuration
    JWT_SECRET_KEY = os.getenv("JWT_SECRET", "change-me-in-production")
    JWT_ACCESS_TOKEN_EXPIRES = int(os.getenv("JWT_EXPIRATION_TIME", "3600"))

    # Security configuration
    BCRYPT_ROUNDS = int(os.getenv("BCRYPT_ROUNDS", "10"))


class DevelopmentConfig(Config):
    """Development environment configuration."""
    ENV = "development"
    DEBUG = True


class TestingConfig(Config):
    """Testing environment configuration."""
    ENV = "testing"
    TESTING = True

    # Use separate test database by default
    # Override DB_NAME to use test database
    DB_NAME = os.getenv("TEST_DB_NAME", "tasks_test")

    # Rebuild database URI with test database name
    # Must be defined after DB_NAME to use the correct value
    SQLALCHEMY_DATABASE_URI = os.getenv(
        "TEST_DATABASE_URI",
        f"postgresql://{os.getenv('DB_USERNAME', 'postgres')}:{os.getenv('DB_PASSWORD', 'postgres')}@{os.getenv('DB_HOST', 'localhost')}:{os.getenv('DB_PORT', '5432')}/{DB_NAME}"
    )

    # Shorter JWT expiration for testing token expiry scenarios
    JWT_ACCESS_TOKEN_EXPIRES = int(os.getenv("TEST_JWT_EXPIRATION_TIME", "300"))  # 5 minutes

    # Use fewer bcrypt rounds in tests for speed
    BCRYPT_ROUNDS = int(os.getenv("TEST_BCRYPT_ROUNDS", "4"))

    # Ensure JWT secret is set for tests
    JWT_SECRET_KEY = os.getenv("JWT_SECRET", "test-secret-key-change-in-production")


class ProductionConfig(Config):
    """Production environment configuration."""
    ENV = "production"
    DEBUG = False

    def __init__(self):
        """Initialize production config and validate required settings."""
        super().__init__()
        # Ensure JWT secret is set in production
        if not os.getenv("JWT_SECRET"):
            raise ValueError("JWT_SECRET must be set in production environment")

    # Set JWT secret from environment (will be validated on init)
    JWT_SECRET_KEY = os.getenv("JWT_SECRET")


# Configuration mapping
config_by_name = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
    "default": Config
}
