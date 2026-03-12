# AgenteCatalogoMateriales - Databricks Deployment Guide

**Status**: Ready for production deployment  
**Last Updated**: March 12, 2026  
**Version**: 1.0.0

---

## Overview

This guide provides step-by-step instructions for deploying **AgenteCatalogoMateriales** on AWS Databricks. The agent uses Databricks Foundation Models (Llama 2 70B) for intelligent material catalog search and specification retrieval.

### What You'll Deploy
- **CatalogAgent**: Main orchestration engine (206 tests, 0.6s response time)
- **NLU Pipeline**: Multi-language entity extraction and intent detection
- **LLM Integration**: Databricks Foundation Models for intelligent summarization
- **S3 Integration**: Seamless document retrieval from S3 catalog storage
- **Caching Layer**: Optimized performance with in-memory + Databricks Volume caching

### Deployment Target
- **Platform**: AWS Databricks (Single/Multi-workspace)
- **Runtime**: Python 3.8+ on Databricks Runtime 13.3+
- **Model**: Databricks Llama 2 70B (Foundation Models)
- **Authentication**: Workspace Secrets + IAM Roles

---

## Prerequisites

### 1. Databricks Workspace
- [x] AWS Databricks workspace provisioned
- [x] Admin access to workspace
- [x] At least one dedicated cluster (8+ cores recommended)
- [x] Databricks CLI installed locally (for secret management)

### 2. AWS S3
- [x] S3 bucket with material catalog files (TablaMateriales.xlsx + material folders)
- [x] IAM role with S3 read access (attached to Databricks cluster)
- [x] Bucket name noted (e.g., `agente-catalogo-materiales`)

### 3. Python/Development
- [x] Git client (to clone the repository)
- [x] Python 3.8+ for local testing
- [x] Databricks CLI configured with workspace credentials

---

## Step 1: Prepare Databricks Workspace

### 1.1 Create Workspace Secrets Scope

First, create a secrets scope in your Databricks workspace for storing credentials:

```bash
# From your local machine with Databricks CLI configured
databricks secrets create-scope --scope agente-catalogo

# Verify scope created
databricks secrets list-scopes
```

### 1.2 Store S3 Credentials (Choose One Path)

**Option A: Using AWS IAM Role (Recommended)**
If your Databricks cluster already has an IAM role with S3 access, skip secret storage.

```bash
# Just verify the role has s3:GetObject, s3:ListBucket permissions
# on your S3 bucket
```

**Option B: Using Access Keys**
If using access keys, store them in Databricks Secrets:

```bash
# Store AWS credentials
databricks secrets put-secret \
  --scope aws-s3 \
  --key aws-access-key-id \
  --string-value "AKIAIOSFODNN7EXAMPLE"

databricks secrets put-secret \
  --scope aws-s3 \
  --key aws-secret-access-key \
  --string-value "wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY"
```

### 1.3 Store S3 Bucket Configuration

```bash
# Store S3 bucket name
databricks secrets put-secret \
  --scope aws-s3 \
  --key s3-bucket-name \
  --string-value "agente-catalogo-materiales"

# Verify secrets stored
databricks secrets list --scope aws-s3
```

---

## Step 2: Clone Repository to Databricks Workspace

### 2.1 Using Databricks Repos (Git Integration)

1. Go to **Workspace** → **Repos** in Databricks UI
2. Click **Create Repo**
3. Select **GitHub** or **AWS CodeCommit** (based on your setup)
4. Enter repository details:
   - **Repository URL**: `https://github.com/your-org/AgenteCatalogoMateriales`
   - **Branch**: `main`
   - **Path**: `/Repos/agente-catalogo/AgenteCatalogoMateriales`
5. Click **Create**

The code will now be available in your workspace at:
```
/Repos/agente-catalogo/AgenteCatalogoMateriales
```

### 2.2 Verify File Structure

Navigate to the repo path and verify:
```
/Repos/agente-catalogo/AgenteCatalogoMateriales/
├── src/
│   ├── agent/
│   ├── config/
│   │   └── databricks_config.py      ← NEW
│   ├── document_loader/
│   ├── llm/
│   ├── nlu/
│   └── models/
├── notebooks/
│   └── AgenteCatalogo_Databricks.py  ← NEW
├── tests/
├── requirements.txt
└── README.md
```

---

## Step 3: Install Dependencies

The agent requires Python packages. Install them in your Databricks cluster:

### 3.1 Create or Select Cluster

1. Go to **Compute** in Databricks
2. Create a new cluster with:
   - **Runtime**: Databricks Runtime 13.3+ (with Python 3.10+)
   - **Worker Type**: At least `i3.xlarge` (8 cores, 64GB)
   - **Workers**: 2-4 (for parallel processing)
   - **Auto-termination**: 30 minutes (optional, for cost control)

### 3.2 Install Requirements in Cluster

Option A: Create an init script (recommended for production):

```sh
dbfs:/agente-catalogo/init_script.sh
```

Content:
```bash
#!/bin/bash
# Install agente-catalogo dependencies
pip install --upgrade pip
pip install -q \
  boto3>=1.26.0 \
  PyPDF2==3.0.1 \
  python-docx==0.8.11 \
  openpyxl==3.11.0 \
  Pillow==10.0.0 \
  pandas==2.0.0 \
  langchain==0.1.0 \
  llama-index==0.9.0 \
  sentence-transformers==2.2.2 \
  numpy==1.24.0 \
  mlflow>=2.8.0
```

Then attach this init script to your cluster:
1. **Compute** → **Your Cluster** → **Configuration**
2. **Advanced options** → **Init scripts**
3. Add: `dbfs:/agente-catalogo/init_script.sh`
4. Click **Confirm** → **Start cluster**

Option B: Run in notebook cell:
```python
%pip install -q boto3 PyPDF2 python-docx openpyxl Pillow pandas langchain llama-index sentence-transformers numpy mlflow
```

---

## Step 4: Import and Run the Agent Notebook

### 4.1 Open Agent Notebook

1. Go to **Workspace** → **Notebooks**
2. Click **Import** → **From file**
3. Upload `notebooks/AgenteCatalogo_Databricks.py`
4. Place in: `/Workspace/agente-catalogo/AgenteCatalogo_Databricks`

### 4.2 Attach to Cluster

1. Open the notebook
2. Click **Attach cluster** (top right)
3. Select your prepared cluster
4. Wait for cluster to start

### 4.3 Run Setup Cells

Run cells in order (Shift + Enter):

**Cell 1**: Initialize Databricks configuration
```
Running... → ✓ Databricks configuration loaded
```

**Cell 2**: Initialize CatalogAgent
```
Running... → ✓ CatalogAgent initialized and ready
```

**Cell 3**: Validation (optional, recommended first time)
```
DATABRICKS SETUP VALIDATION
✓ Databricks Host: https://...
✓ S3 Bucket: agente-catalogo-materiales
✓ LLM Model: databricks-llama2-70b
✓ LLM Provider: databricks-foundation-models
✓ CatalogAgent Initialized
Validation: 5/5 checks passed
```

---

## Step 5: Test the Agent

### 5.1 Run Example Queries

**Test 1: Query by SAP Code**
```python
result1 = query_catalog("Show me the specifications for SAP code 1102214")
```

Expected output:
```
============================================================
CATALOG QUERY RESULTS
============================================================

Query: Show me the specifications for SAP code 1102214
Confidence: 85%

Answer:
SAP Code: 1102214
Material: Safety Valve Superlift
...specifications...

Sources (3):
  • specifications.pdf (pages: 1-2)
  • datasheet.docx (pages: 1)
  • image_001.jpg (1 page)

============================================================
```

**Test 2: Query by Material Name**
```python
result2 = query_catalog("What are the specs for valves?")
```

**Test 3: Batch Processing**
```python
batch_queries = [
    "Get SAP code for safety valve",
    "Show specs for motor 2045001",
]
batch_results = batch_query(batch_queries)
display(batch_results)  # Displays as table
```

### 5.2 Verify Performance

Monitor in the notebook:
- **Response Time**: Should be <10 seconds per query
- **Confidence Score**: 0.7-0.95 (higher = more relevant)
- **Cache Hit Rate**: Increases on repeat queries

---

## Step 6: Production Deployment

### 6.1 Create Production Notebook for Multi-User Access

1. Create a new notebook: `/Workspace/agente-catalogo/AgenteCatalogo_Users`
2. Copy the orchestrator content but add:

```python
# Add widgets for user input
dbutils.widgets.text("query", "What are the specs for?", "Material Query")
dbutils.widgets.dropdown("scope", "All", ["All", "By SAP Code", "By Name"], "Search Scope")

query_text = dbutils.widgets.get("query")
scope = dbutils.widgets.get("scope")

# Run query
result = agent.query(query_text)
print(f"Answer: {result.answer}")
```

3. Deploy as **Job** → Scheduled

### 6.2 Create REST API Endpoint (Optional - Phase 5)

For REST API access (beyond notebook), create a Flask app:

```python
# In /Workspace/agente-catalogo/api_server.py
from flask import Flask, request, jsonify
from src.agent.catalog_agent import CatalogAgent

app = Flask(__name__)
agent = CatalogAgent(...)

@app.route('/api/query', methods=['POST'])
def query():
    data = request.json
    result = agent.query(data['question'])
    return jsonify({
        'answer': result.answer,
        'confidence': result.confidence,
    })

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=8000)
```

Then deploy using [Databricks Model Serving](https://docs.databricks.com/machine-learning/serving/index.html).

### 6.3 Enable Audit Logging

In `.env` or Databricks Secrets, enable logging:

```python
import logging
logging.basicConfig(
    level=logging.INFO,
    handlers=[
        logging.FileHandler('/Workspace/agente-catalogo/logs/agent.log'),
        logging.StreamHandler(),
    ]
)
```

---

## Step 7: Monitoring & Maintenance

### 7.1 Monitor Agent Performance

Create a monitoring dashboard:

```python
# In a separate notebook: /Workspace/agente-catalogo/Monitoring
import pandas as pd

metrics = {
    'total_queries': agent.stats['total_queries'],
    'avg_response_time': agent.stats['avg_response_time'],
    'cache_hit_rate': agent.cache.hit_rate if agent.cache else 0,
    'avg_confidence': agent.stats['avg_confidence'],
}

df_metrics = pd.DataFrame([metrics])
display(df_metrics)

# Optional: Write to Delta table for analysis
df_metrics.write.mode('append').saveAsTable('agente_catalogo.metrics')
```

### 7.2 Update Material Catalog

When S3 documents change:

```python
# Refresh the material index
agent.material_index = None  # Clear cache
agent.initialize()  # Reload from S3
```

### 7.3 Version Control & Rollback

Maintain versioned notebooks:
```
/Workspace/agente-catalogo/
├── AgenteCatalogo_v1.0 (production)
├── AgenteCatalogo_v1.1 (staging)
└── AgenteCatalogo_dev (testing)
```

---

## Troubleshooting

### Issue: "S3 bucket not found"

**Cause**: S3 credentials not configured  
**Solution**:
```bash
# Re-configure secrets
databricks secrets put-secret --scope aws-s3 --key s3-bucket-name --string-value "your-bucket"

# In notebook, run validation:
validate_databricks_setup()
```

### Issue: "Foundation Models not available"

**Cause**: Cluster doesn't support Foundation Models  
**Solution**:
- Use Databricks Runtime 13.3+
- Ensure cluster has access to Foundation Models (available in most Databricks regions)
- Check MLflow availability: `dbutils.notebook.run("test", 60)`

### Issue: "Import error for src modules"

**Cause**: Repository path incorrect  
**Solution**:
```python
# In first notebook cell, verify path:
import sys
sys.path.insert(0, '/Repos/agente-catalogo/AgenteCatalogoMateriales')

# Then import
from src.agent.catalog_agent import CatalogAgent
```

### Issue: "Timeout on large queries"

**Cause**: Document size exceeds token limits  
**Solution**:
```python
# In CatalogAgent, reduce max_tokens or chunk documents:
agent = CatalogAgent(
    ...,
    llm_model="databricks-llama2-70b",
    # Add custom chunking
)
```

---

## Performance Tuning

### 1. Optimize Cluster Size

| Use Case | Worker Type | Workers | Throughput |
|----------|------------|---------|-----------|
| Development | `i3.xlarge` | 2 | 10 queries/hour |
| Production | `i3.2xlarge` | 4 | 100 queries/hour |
| Enterprise | `m5.xlarge` cluster + autoscaling | 4-16 | 1000+ queries/hour |

### 2. Enable Caching

```python
agent = CatalogAgent(
    ...,
    enable_caching=True,
    cache_max_size_mb=500,  # 500MB cache on prod
)
```

### 3. Optimize LLM Parameters

```python
# Reduce latency for faster responses
agent.llm_client.temperature = 0.3  # Lower = more deterministic
agent.llm_client.max_tokens = 1000  # Reduce from 1500
```

---

## Security Best Practices

1. **Secrets Management**
   - Store all credentials in Databricks Secrets (never in code)
   - Rotate keys quarterly
   - Use IAM roles when possible (instead of access keys)

2. **Network Security**
   - Restrict cluster access via VPC security groups
   - Use private endpoints for S3 (if in same VPC)
   - Enable workspace IP whitelisting

3. **Audit & Compliance**
   - Log all queries to Delta Lake
   - Enable Databricks audit logs
   - Regular security audits

4. **Access Control**
   - Use workspace-level permissions for notebooks
   - Assign cluster access to specific users/groups
   - Review secrets access regularly

---

## Scaling for Production

### High-Volume Scenarios (1000+ queries/day)

1. **Multi-Cluster Setup**
   - Load balancer across Databricks clusters
   - Read replicas for S3 caching

2. **Database Optimization**
   - Use Delta Lake for material index (faster than S3)
   - Enable Z-order on frequently-queried columns

3. **Parallel Processing**
   - Use PySpark for batch queries
   - Distribute PDF/DOCX parsing across workers

### Cost Optimization

- **Spot Instances**: 40-60% cost savings
- **Reserved Capacity**: 30% discount for committed workloads
- **Auto-scaling**: Right-size clusters for demand

---

## Cleanup & Deprovisioning

If you need to remove the agent:

```bash
# Remove Databricks secrets
databricks secrets delete --scope agente-catalogo

# Delete notebooks
databricks workspace delete --recursive /Workspace/agente-catalogo

# Delete cluster
databricks clusters delete --cluster-id <cluster-id>
```

---

## Support & Next Steps

### Additional Resources
- [Databricks Documentation](https://docs.databricks.com)
- [Foundation Models API](https://docs.databricks.com/machine-learning/foundation-models/index.html)
- [MLflow on Databricks](https://docs.databricks.com/mlflow/index.html)

### Next Phase (Phase 5)
- [ ] REST API deployment with Flask/FastAPI
- [ ] Advanced caching with Redis
- [ ] Performance benchmarking
- [ ] Custom model fine-tuning
- [ ] Multi-language support expansion

### Contact
For deployment issues or feature requests, contact the development team.

---

**Deployment Checklist**

- [ ] Databricks workspace created
- [ ] S3 bucket with material catalog configured
- [ ] Workspace secrets created (S3 bucket, credentials)
- [ ] Cluster provisioned (runtime 13.3+, 8+ cores)
- [ ] Repository cloned to Databricks Repos
- [ ] Dependencies installed via init script
- [ ] Agent notebook imported
- [ ] Test queries executed successfully
- [ ] Validation check passed (5/5)
- [ ] Performance baseline established
- [ ] Production notebook deployed
- [ ] Monitoring dashboard created
- [ ] Security audit completed

**Status**: Ready for production

---

**Last Updated**: March 12, 2026  
**Version**: 1.0.0  
**Deployed By**: [Your Name]  
**Deployment Date**: [Date]
