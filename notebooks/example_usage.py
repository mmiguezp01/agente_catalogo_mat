"""Example usage of the catalog agent - demonstrating all 4 query flows."""

import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.agent.catalog_agent import CatalogAgent
from src.document_loader.s3_loader import S3DocumentLoader
from src.utils.config import (
    configure_logging,
    get_env,
    load_env,
    validate_s3_config,
)


def main() -> None:
    """Example: Initialize agent and demonstrate all 4 query flows."""
    # Setup
    load_env()
    configure_logging("INFO")

    print("\n" + "=" * 70)
    print("AgenteCatalogoMateriales - Example Usage (All 4 Flows)")
    print("=" * 70 + "\n")

    # Validate configuration
    if not validate_s3_config():
        print("❌ S3 Configuration incomplete. Please check .env file.")
        print("\nRequired variables:")
        print("  - AWS_REGION")
        print("  - S3_BUCKET_NAME")
        print("  - AWS_ACCESS_KEY_ID")
        print("  - AWS_SECRET_ACCESS_KEY")
        return

    # Initialize S3 loader and agent
    print("📦 Initializing S3 Document Loader...")
    loader = S3DocumentLoader(
        bucket_name=get_env("S3_BUCKET_NAME"),
        region_name=get_env("AWS_REGION", "us-east-1"),
    )

    print("🤖 Creating Catalog Agent...")
    agent = CatalogAgent(
        document_loader=loader,
        llm_model=get_env("LLM_MODEL", "gemini-pro"),
        llm_api_key=get_env("LLM_API_KEY"),
    )

    print("📚 Loading material index from S3...")
    try:
        agent.initialize()
        print(f"✓ Agent initialized with {len(agent.material_index)} "
              f"materials\n")
    except Exception as e:
        print(f"❌ Failed to initialize agent: {e}")
        print("\nMake sure TablaMateriales.xlsx exists in S3 bucket root.")
        return

    # --- Flow 1: Get Specifications by SAP Code ---
    print("\n" + "=" * 70)
    print("FLOW 1: Get Specifications by SAP Code")
    print("=" * 70)
    print("\nExample: Get specifications for SAP code '1102214'")
    print("-" * 70)

    result = agent.get_specifications_by_sap("1102214")
    print(f"Query: {result.query}")
    print(f"SAP Code: {result.sap_code}")
    print(f"\nAnswer:\n{result.answer}")
    if result.source_documents:
        print(f"\nSource Documents ({len(result.source_documents)}):")
        for doc in result.source_documents[:3]:
            print(f"  • {doc}")
    if result.error:
        print(f"\n⚠️  Error: {result.error}")

    # --- Flow 2: Get Specifications by Material Name ---
    print("\n" + "=" * 70)
    print("FLOW 2: Get Specifications by Material Name")
    print("=" * 70)
    print("\nExample: Get specifications for 'Válvula'")
    print("-" * 70)

    result = agent.get_specifications_by_name("Válvula")
    print(f"Query: {result.query}")
    print(f"\nAnswer:\n{result.answer}")
    if result.error:
        print(f"\n⚠️  Error: {result.error}")
        print("\nNote: If 'Ambiguous material name' error occurs, the system")
        print("asks user to clarify which variant they want.")

    # --- Flow 3: Get SAP Code by Material Name ---
    print("\n" + "=" * 70)
    print("FLOW 3: Get SAP Code by Material Name")
    print("=" * 70)
    print("\nExample: Get SAP code for 'Motor'")
    print("-" * 70)

    result = agent.get_sap_code_by_name("Motor")
    print(f"Query: {result.query}")
    print(f"\nAnswer:\n{result.answer}")
    if result.sap_code and isinstance(result.sap_code, str):
        print(f"\nResolved SAP Code: {result.sap_code}")

    # --- Flow 4: Get Material Images ---
    print("\n" + "=" * 70)
    print("FLOW 4: Get Material Images by SAP Code")
    print("=" * 70)
    print("\nExample: Get images for SAP code '1102214'")
    print("-" * 70)

    result = agent.get_material_images("1102214")
    print(f"Query: {result.query}")
    print(f"SAP Code: {result.sap_code}")
    print(f"\nAnswer:\n{result.answer}")
    if result.source_images:
        print(f"\nImage URLs:")
        for url in result.source_images:
            print(f"  {url}")
    if result.error:
        print(f"\n⚠️  Error: {result.error}")

    # --- Summary ---
    print("\n" + "=" * 70)
    print("SUMMARY")
    print("=" * 70)
    print("""
The agent implements 4 core query flows:

1. Get Specifications by SAP Code
   - Input: SAP code (e.g., "1102214")
   - Output: Specifications from all documents + S3 links

2. Get Specifications by Material Name
   - Input: Material name (full or partial)
   - Output: Specs, or asks for clarification if ambiguous

3. Get SAP Code by Material Name
   - Input: Material name
   - Output: SAP code(s) matching the name

4. Get Material Images by SAP Code
   - Input: SAP code
   - Output: Image filenames + S3 URLs

Key Features:
✓ Knowledge base is exclusive source of truth (S3 only)
✓ Handles ambiguous material names (asks for clarification)
✓ Clear error messages when materials not found
✓ Returns source documents and S3 links
✓ Supports PDF, DOCX, XLSX, and image files
✓ LLM integration ready (Phase 4)
    """)


if __name__ == "__main__":
    main()
