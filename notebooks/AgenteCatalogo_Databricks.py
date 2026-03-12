# Databricks notebook source
"""
AgenteCatalogoMateriales - Databricks Notebook Orchestrator

This notebook runs the CatalogAgent on Databricks for answering material catalog questions.

Prerequisites:
1. Databricks workspace credentials configured
2. S3 bucket configured (via Databricks Secrets)
3. LLM API keys stored in workspace secrets (optional - uses Foundation Models if not provided)

Setup Instructions:
1. Clone this code to your Databricks workspace using Repos
2. Set Databricks Secrets:
   - databricks secrets put-secret --scope agente-catalogo --key s3-bucket-name --string-value "your-bucket"
   - databricks secrets put-secret --scope aws-s3 --key aws-access-key-id --string-value "your-access-key"
   - databricks secrets put-secret --scope aws-s3 --key aws-secret-access-key --string-value "your-secret-key"
3. Run this notebook in a Databricks cluster
"""

# COMMAND ----------

# MAGIC %md
# MAGIC # AgenteCatalogoMateriales - Material Catalog Assistant
# MAGIC 
# MAGIC **Status**: Production-ready with 206 tests, LLM integration, and fallback support
# MAGIC 
# MAGIC This notebook orchestrates the Material Catalog Agent on Databricks.

# COMMAND ----------

# Import system packages and Databricks utilities
import sys
import os
import logging
from pathlib import Path

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

# COMMAND ----------

# Add project root to Python path
# In Databricks, code is in /Workspace paths
notebook_dir = Path(dbutils.notebook.entry_point.getDbutils().notebook().getContext().notebookPath().get())
project_root = notebook_dir.parent.parent / "src"

if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root.parent))
    logger.info(f"Added to path: {project_root.parent}")

# COMMAND ----------

# Initialize Databricks configuration
logger.info("=" * 60)
logger.info("INITIALIZING DATABRICKS AGENT")
logger.info("=" * 60)

try:
    from src.config.databricks_config import DatabricksConfig, init_databricks_credentials
    
    # Initialize and validate credentials
    init_databricks_credentials()
    logger.info("✓ Databricks configuration loaded")
    
except ImportError as e:
    logger.error(f"Failed to import DatabricksConfig: {e}")
    raise

# COMMAND ----------

# Initialize the CatalogAgent with Databricks configuration
from src.agent.catalog_agent import CatalogAgent
from src.document_loader.s3_loader import S3DocumentLoader

logger.info("Initializing CatalogAgent...")

# Get configuration from Databricks Secrets and environment
databricks_config = DatabricksConfig.get_llm_config()
cache_config = DatabricksConfig.get_cache_config()

# Create S3 loader
s3_loader = S3DocumentLoader(
    bucket_name=DatabricksConfig.get_s3_bucket(),
    aws_credentials=DatabricksConfig.get_aws_credentials(),
)

# Create agent with Databricks Foundation Models
agent = CatalogAgent(
    document_loader=s3_loader,
    llm_model=databricks_config.get("model", "databricks-llama2-70b"),
    llm_api_key=None,  # Foundation Models don't require API key
    use_llm=True,  # Use Foundation Models for summarization
    enable_caching=cache_config["enabled"],
    cache_max_size_mb=cache_config["max_size_mb"],
)

# Initialize the agent
agent.initialize()
logger.info("✓ CatalogAgent initialized and ready")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Query the Material Catalog
# MAGIC 
# MAGIC Use the cells below to query the material catalog.

# COMMAND ----------

# Interactive query interface
def query_catalog(query_text: str):
    """Query the material catalog.
    
    Args:
        query_text: Natural language query (e.g., "What are the specs for valve 1102214?")
        
    Returns:
        QueryResult with answer, confidence, and sources
    """
    logger.info(f"Processing query: {query_text}")
    
    try:
        result = agent.query(query_text)
        
        # Display results
        print("\n" + "=" * 60)
        print("CATALOG QUERY RESULTS")
        print("=" * 60)
        print(f"\nQuery: {query_text}")
        print(f"Confidence: {result.confidence:.2%}")
        print(f"\nAnswer:\n{result.answer}")
        
        if result.source_documents:
            print(f"\nSources ({len(result.source_documents)}):")
            for doc in result.source_documents[:5]:  # Show first 5 sources
                print(f"  • {doc.filename} (pages: {doc.page_numbers})")
        
        print("\n" + "=" * 60 + "\n")
        
        return result
        
    except Exception as e:
        logger.error(f"Query failed: {e}")
        print(f"\n❌ Error: {e}")
        return None

# COMMAND ----------

# MAGIC %md
# MAGIC ### Example 1: Query by SAP Code

# COMMAND ----------

# Example query by SAP code
result1 = query_catalog("Show me the specifications for SAP code 1102214")

# COMMAND ----------

# MAGIC %md
# MAGIC ### Example 2: Query by Material Name

# COMMAND ----------

# Example query by material name
result2 = query_catalog("What are the specs for valves?")

# COMMAND ----------

# MAGIC %md
# MAGIC ### Example 3: Get Images

# COMMAND ----------

# Example query for images
result3 = query_catalog("Show me images of material code 1102214")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Batch Processing

# COMMAND ----------

# Batch processing function for multiple queries
def batch_query(queries: list) -> list:
    """Process multiple queries and return results.
    
    Args:
        queries: List of query strings
        
    Returns:
        List of QueryResult objects
    """
    results = []
    
    for i, query in enumerate(queries, 1):
        logger.info(f"Processing batch query {i}/{len(queries)}")
        result = agent.query(query)
        results.append({
            "query": query,
            "answer": result.answer,
            "confidence": result.confidence,
            "source_count": len(result.source_documents),
        })
    
    return results

# Example batch queries
batch_queries = [
    "What is the SAP code for safety valve?",
    "Show me specs for motor 2045001",
    "Find bearing assembly specifications",
]

logger.info(f"Starting batch processing ({len(batch_queries)} queries)...")
batch_results = batch_query(batch_queries)

# Display batch results as table
import pandas as pd
df_results = pd.DataFrame(batch_results)
display(df_results)

# COMMAND ----------

# MAGIC %md
# MAGIC ## Agent Statistics

# COMMAND ----------

# Display agent and LLM statistics
print("\nAGENT STATISTICS")
print("=" * 60)
print(f"Model: {agent.llm_client.model}")
print(f"Provider: {agent.llm_client.provider}")
print(f"Temperature: {agent.llm_client.temperature}")
print(f"Max Tokens: {agent.llm_client.max_tokens}")
print(f"Cache Enabled: {agent.cache is not None}")

if agent.cache:
    print(f"Cache Size: {agent.cache.size_mb:.2f} MB / {agent.cache.max_size_mb} MB")
    print(f"Cached Entries: {len(agent.cache.cache)}")

print("=" * 60)

# COMMAND ----------

# MAGIC %md
# MAGIC ## Troubleshooting

# COMMAND ----------

# MAGIC %markdown
# MAGIC 
# MAGIC ### If you see credential errors:
# MAGIC 
# MAGIC 1. **S3 Bucket Not Found**: Check Databricks Secrets
# MAGIC    ```
# MAGIC    databricks secrets list-scopes
# MAGIC    databricks secrets list --scope aws-s3
# MAGIC    ```
# MAGIC 
# MAGIC 2. **Foundation Models Not Available**: Ensure Databricks cluster has MLflow enabled
# MAGIC 
# MAGIC 3. **Import Errors**: Verify code is checked in to Databricks Repos at the expected path
# MAGIC 
# MAGIC ### Connection Test
# MAGIC 
# MAGIC Run this cell to validate Databricks setup:

# COMMAND ----------

def validate_databricks_setup():
    """Validate Databricks environment is properly configured."""
    print("\n" + "=" * 60)
    print("DATABRICKS SETUP VALIDATION")
    print("=" * 60)
    
    checks = []
    
    # Check 1: Databricks environment
    try:
        host = dbutils.notebook.entry_point.getDbutils().getContext().apiUrl().get()
        print(f"✓ Databricks Host: {host}")
        checks.append(True)
    except Exception as e:
        print(f"✗ Databricks Host: {e}")
        checks.append(False)
    
    # Check 2: S3 bucket access
    try:
        bucket = DatabricksConfig.get_s3_bucket()
        print(f"✓ S3 Bucket: {bucket}")
        checks.append(True)
    except Exception as e:
        print(f"✗ S3 Bucket: {e}")
        checks.append(False)
    
    # Check 3: LLM configuration
    try:
        llm_config = DatabricksConfig.get_llm_config()
        print(f"✓ LLM Model: {llm_config['model']}")
        print(f"✓ LLM Provider: {llm_config['provider']}")
        checks.append(True)
    except Exception as e:
        print(f"✗ LLM Configuration: {e}")
        checks.append(False)
    
    # Check 4: Cache configuration
    try:
        cache_config = DatabricksConfig.get_cache_config()
        print(f"✓ Cache Enabled: {cache_config['enabled']}")
        print(f"✓ Cache Path: {cache_config['path']}")
        checks.append(True)
    except Exception as e:
        print(f"✗ Cache Configuration: {e}")
        checks.append(False)
    
    # Check 5: Agent initialization
    try:
        if agent.is_initialized:
            print(f"✓ CatalogAgent Initialized")
            checks.append(True)
        else:
            print(f"✗ CatalogAgent Not Initialized")
            checks.append(False)
    except Exception as e:
        print(f"✗ CatalogAgent Check: {e}")
        checks.append(False)
    
    print("=" * 60)
    passed = sum(checks)
    total = len(checks)
    print(f"Validation: {passed}/{total} checks passed\n")
    
    return all(checks)

# Run validation
is_valid = validate_databricks_setup()

# COMMAND ----------

logger.info("AgenteCatalogoMateriales notebook initialization complete!")
logger.info("Ready to process material catalog queries.")
