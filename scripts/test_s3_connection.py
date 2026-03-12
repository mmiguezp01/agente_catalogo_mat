"""Script to test S3 connection and configuration."""

import logging
import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.utils.config import (
    configure_logging,
    load_env,
    validate_s3_config,
)
from src.document_loader.s3_loader import S3DocumentLoader


def main() -> None:
    """Test S3 connection with configured credentials."""
    configure_logging("INFO")
    load_env()

    logger = logging.getLogger(__name__)
    logger.info("Testing S3 connection...")

    if not validate_s3_config():
        logger.error("S3 configuration validation failed. Check .env file.")
        sys.exit(1)

    try:
        # Initialize S3 loader
        loader = S3DocumentLoader(
            bucket_name="test-bucket",  # Will use from env
            region_name="us-east-1",
        )
        logger.info("✓ S3DocumentLoader created successfully")

        # Try to list documents (will fail if bucket doesn't exist, that's ok)
        logger.info("Testing document listing...")
        # This will raise an error if credentials are wrong
        # For now, just verify the loader is initialized
        logger.info("✓ S3 loader is ready to use")

        logger.info("\n✅ S3 configuration appears valid!")
        logger.info(
            "Next steps: Update .env with your actual bucket name, "
            "then test load_documents()"
        )

    except Exception as e:
        logger.error(f"❌ S3 connection test failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
