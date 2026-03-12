"""Databricks-specific configuration and credential management.

This module handles:
- Databricks secrets API (dbutils.secrets.get) for production
- Environment variables for local development  
- Foundation Models endpoint configuration
- S3 authentication via IAM/workspace secrets
- Workspace initialization

Works seamlessly in both Databricks notebooks and local Python environments.
"""

import logging
import os
from typing import Optional

logger = logging.getLogger(__name__)


class DatabricksConfig:
    """Central configuration for Databricks deployment."""
    
    @staticmethod
    def is_databricks_environment() -> bool:
        """Check if running in Databricks notebook environment."""
        return "DATABRICKS_HOST" in os.environ or "DATABRICKS_TOKEN" in os.environ
    
    @staticmethod
    def get_secret(secret_name: str, scope: str = "agente-catalogo") -> str:
        """Retrieve secret from Databricks Workspace Secrets or environment.
        
        Priority:
        1. Databricks Secrets API (if in notebook)
        2. Environment variables (dev/testing)
        
        Args:
            secret_name: Name of the secret (e.g., "aws-access-key")
            scope: Scope name in Databricks Secrets (default "agente-catalogo")
            
        Returns:
            Secret value
            
        Raises:
            ValueError: If secret not found in either location
        """
        # First, try Databricks secrets API
        if DatabricksConfig.is_databricks_environment():
            try:
                # Import dbutils only when needed (available in notebooks)
                dbutils = globals().get('dbutils')
                if dbutils is None:
                    # Try to get dbutils from the Databricks notebook context
                    try:
                        from pyspark.dbutils import DBUtils
                        dbutils = DBUtils(None)
                    except Exception:
                        dbutils = None
                
                if dbutils is not None:
                    secret_value = dbutils.secrets.get(scope=scope, key=secret_name)
                    logger.debug(f"Retrieved secret '{secret_name}' from Databricks Secrets")
                    return secret_value
            except Exception as e:
                logger.warning(f"Failed to retrieve secret from Databricks Secrets: {e}")
                # Fall through to environment variables
        
        # Fallback to environment variables
        env_key = f"{secret_name.upper().replace('-', '_')}"
        env_value = os.getenv(env_key)
        
        if env_value:
            logger.debug(f"Retrieved '{env_key}' from environment variables")
            return env_value
        
        raise ValueError(
            f"Secret '{secret_name}' not found in Databricks Secrets scope '{scope}' "
            f"or environment variable '{env_key}'. "
            f"Expected environment variable format: {env_key}=<value>"
        )
    
    @staticmethod
    def get_aws_credentials() -> dict:
        """Get AWS credentials for S3 access.
        
        On Databricks: Retrieves from Workspace Secrets
        Locally: Reads from environment variables
        
        Returns:
            Dictionary with 'access_key_id' and 'secret_access_key'
        """
        try:
            access_key = DatabricksConfig.get_secret("aws-access-key-id", scope="aws-s3")
            secret_key = DatabricksConfig.get_secret("aws-secret-access-key", scope="aws-s3")
            return {
                "access_key_id": access_key,
                "secret_access_key": secret_key,
            }
        except ValueError:
            # Fallback: Let boto3 use IAM role or environment credentials
            logger.info("AWS credentials not in Databricks Secrets; using IAM role or env vars")
            return {}
    
    @staticmethod
    def get_s3_bucket() -> str:
        """Get S3 bucket name for material catalog storage.
        
        Reads from:
        1. Databricks Secrets: s3-bucket-name
        2. Environment variable: S3_BUCKET_NAME
        
        Returns:
            S3 bucket name
        """
        try:
            return DatabricksConfig.get_secret("s3-bucket-name", scope="aws-s3")
        except ValueError:
            bucket = os.getenv("S3_BUCKET_NAME")
            if bucket:
                return bucket
            raise ValueError(
                "S3_BUCKET_NAME not found. Set in Databricks Secrets (scope: aws-s3, "
                "key: s3-bucket-name) or environment variable S3_BUCKET_NAME"
            )
    
    @staticmethod
    def get_databricks_foundation_models_endpoint() -> Optional[str]:
        """Get Databricks Foundation Models endpoint URI.
        
        On Databricks: Uses /Foundation-Model endpoint
        Returns: Optional endpoint URI (None = use default)
        """
        if DatabricksConfig.is_databricks_environment():
            # In Databricks, Foundation Models are accessed via built-in endpoint
            # The LLMClient will auto-detect this
            return None  # Use default Databricks Foundation Models
        
        # Locally, user can specify custom endpoint if testing
        return os.getenv("DATABRICKS_FOUNDATION_MODELS_ENDPOINT")
    
    @staticmethod
    def get_llm_config() -> dict:
        """Get LLM configuration for Databricks Foundation Models.
        
        Returns:
            Dictionary with LLM settings:
            - model: Model name (e.g., "databricks-llama2-70b")
            - provider: "databricks-foundation-models"
            - endpoint: Optional custom endpoint
            - use_foundation_models: True for Databricks notebooks
        """
        return {
            "provider": "databricks-foundation-models",
            "model": "databricks-llama2-70b",  # Default; can be overridden
            "endpoint": DatabricksConfig.get_databricks_foundation_models_endpoint(),
            "use_foundation_models": DatabricksConfig.is_databricks_environment(),
        }
    
    @staticmethod
    def get_cache_config() -> dict:
        """Get cache configuration (Volume path in Databricks).
        
        Returns:
            Dictionary with cache settings:
            - enabled: Whether to enable caching
            - max_size_mb: Max cache size
            - path: Where to store cache (Databricks Volume path if available)
        """
        if DatabricksConfig.is_databricks_environment():
            # In Databricks, use Volumes for persistent cache
            username = os.getenv("DATABRICKS_USER", "shared")
            cache_path = f"/Volumes/agente-catalogo/data/{username}/cache"
            return {
                "enabled": True,
                "max_size_mb": 500,  # Larger in production
                "path": cache_path,
                "volume_backed": True,
            }
        else:
            # Locally, use file system
            return {
                "enabled": True,
                "max_size_mb": 100,
                "path": ".cache",
                "volume_backed": False,
            }
    
    @staticmethod
    def log_configuration():
        """Log current configuration (for debugging)."""
        logger.info(f"Databricks Environment: {DatabricksConfig.is_databricks_environment()}")
        logger.info(f"LLM Config: {DatabricksConfig.get_llm_config()}")
        logger.info(f"Cache Config: {DatabricksConfig.get_cache_config()}")
        
        try:
            s3_bucket = DatabricksConfig.get_s3_bucket()
            logger.info(f"S3 Bucket: {s3_bucket}")
        except ValueError as e:
            logger.warning(f"S3 Configuration: {e}")


# Convenience functions for notebook use
def init_databricks_credentials():
    """Initialize and validate Databricks credentials.
    
    Called once in notebook startup to verify secrets are accessible.
    Raises errors early if configuration is missing.
    """
    logger.info("Initializing Databricks credentials...")
    
    try:
        aws_creds = DatabricksConfig.get_aws_credentials()
        logger.info("✓ AWS credentials loaded")
    except Exception as e:
        logger.warning(f"AWS credentials: {e}")
    
    try:
        s3_bucket = DatabricksConfig.get_s3_bucket()
        logger.info(f"✓ S3 bucket configured: {s3_bucket}")
    except Exception as e:
        logger.error(f"S3 bucket: {e}")
        raise
    
    try:
        llm_config = DatabricksConfig.get_llm_config()
        logger.info(f"✓ LLM configured: {llm_config['model']}")
    except Exception as e:
        logger.error(f"LLM configuration: {e}")
        raise
    
    DatabricksConfig.log_configuration()
    logger.info("✓ Databricks initialization complete")
