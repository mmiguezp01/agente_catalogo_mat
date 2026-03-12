"""Configuration and utilities."""

import logging
import os
from pathlib import Path

from dotenv import load_dotenv


def configure_logging(level: str = "INFO") -> None:
    """Configure logging for the application.
    
    Args:
        level: Logging level (DEBUG, INFO, WARNING, ERROR)
    """
    logging.basicConfig(
        level=level,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    )


def load_env(env_file: str = ".env") -> None:
    """Load environment variables from .env file.
    
    Args:
        env_file: Path to .env file (defaults to project root)
    """
    env_path = Path(env_file)
    if env_path.exists():
        load_dotenv(env_path)
    else:
        logging.warning(f"Environment file not found: {env_path}")


def get_env(key: str, default: str = "") -> str:
    """Get environment variable with optional default.
    
    Args:
        key: Environment variable name
        default: Default value if not found
        
    Returns:
        Environment variable value or default
    """
    return os.getenv(key, default)


def validate_s3_config() -> bool:
    """Validate required S3 configuration.
    
    Returns:
        True if all required S3 variables are set
    """
    required_vars = [
        "AWS_REGION",
        "S3_BUCKET_NAME",
        "AWS_ACCESS_KEY_ID",
        "AWS_SECRET_ACCESS_KEY",
    ]
    missing = [var for var in required_vars if not get_env(var)]
    
    if missing:
        logging.error(f"Missing S3 configuration: {', '.join(missing)}")
        return False
    
    return True


def validate_llm_config() -> bool:
    """Validate required LLM configuration.
    
    Returns:
        True if all required LLM variables are set
    """
    required_vars = ["LLM_MODEL", "LLM_API_KEY"]
    missing = [var for var in required_vars if not get_env(var)]
    
    if missing:
        logging.error(f"Missing LLM configuration: {', '.join(missing)}")
        return False
    
    return True
