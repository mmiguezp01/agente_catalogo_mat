# Phase 4: LLM Integration Guide

## Overview

Phase 4 integrates the LLMClient into CatalogAgent for intelligent answer summarization while maintaining strict adherence to the "S3-only knowledge base" constraint.

**Status**: ✅ Complete with 11 new integration tests
**All Tests**: 206 passing

## Architecture

### Integration Points

```
CatalogAgent.__init__()
    ├─ Creates optional LLMClient instance
    └─ Stores use_llm flag for fallback behavior

CatalogAgent.initialize()
    ├─ Loads MaterialIndex
    ├─ Creates RequestParser
    └─ Initializes LLMClient (if enabled)

CatalogAgent.get_specifications_by_sap()
    └─ Calls _compile_specifications()
        ├─ If LLM enabled: LLMClient.summarize_specifications()
        └─ If LLM fails: Fallback sentence extraction

CatalogAgent._compile_specifications()
    ├─ Concatenates documents
    ├─ Sends to LLM for summarization (if available)
    ├─ Returns (answer, confidence_score) tuple
    └─ Falls back to smart extraction if needed
```

### Key Features

**1. LLM-Based Summarization**
- Supports multiple providers: Gemini, OpenAI, Llama, Databricks
- Configurable temperature and max tokens
- Intelligent prompt templates for specifications extraction
- Confidence scoring based on answer quality

**2. Graceful Fallback**
- If LLM unavailable: Uses keyword-based sentence extraction
- If LLM fails: Continues with fallback (no exceptions)
- If API key missing: Logs warning and uses fallback

**3. Knowledge-Base-Only Constraint**
```python
SYSTEM_PROMPT = """You answer EXCLUSIVELY based on provided documents.
Never use background knowledge.
If information not in documents, say so explicitly."""
```

**4. Source Document Tracking**
- All answers include source document IDs
- Confidence scores reflect document availability
- Metadata preserved in QueryResult

## Usage Examples

### With LLM Enabled (Recommended)

```python
from src.agent.catalog_agent import CatalogAgent
from src.document_loader.s3_loader import S3DocumentLoader

# Create agent with LLM enabled
agent = CatalogAgent(
    document_loader=S3DocumentLoader(bucket="catalog-materials"),
    llm_model="gemini-pro",
    llm_api_key=os.getenv("GEMINI_API_KEY"),
    use_llm=True,  # Enable LLM
)

# Initialize (loads index + LLM)
agent.initialize()

# Query - automatically uses LLM for summarization
result = agent.get_specifications_by_sap("1102214")
print(f"Answer: {result.answer}")
print(f"Confidence: {result.confidence}")
```

### Without LLM (Fallback Mode)

```python
# Create agent without LLM (dev/test mode)
agent = CatalogAgent(
    document_loader=mock_loader,
    use_llm=False,  # Disable LLM
)

agent.initialize()

# Works, but uses fallback summarization
result = agent.get_specifications_by_sap("1102214")
```

### Via Natural Language Query

```python
# CatalogAgent.query() routes to appropriate flow
result = agent.query("I need specs for 1102214")
# Routes to Flow 1 (get_specifications_by_sap)

result = agent.query("Show me all Válvula specifications")
# Routes to Flow 2 (get_specifications_by_name) 
# Uses RequestParser NLU pipeline
```

## Configuration

### LLM Client Parameters

| Parameter | Default | Description |
|-----------|---------|-------------|
| `model` | "gemini-pro" | Model identifier |
| `api_key` | None | API key for provider |
| `temperature` | 0.3 | Sampling temperature (lower = more consistent) |
| `max_tokens` | 1500 | Maximum response length |
| `timeout` | 30 | Request timeout in seconds |

### Agent Parameters

| Parameter | Default | Description |
|-----------|---------|-------------|
| `use_llm` | True | Enable/disable LLM |
| `llm_model` | "gemini-pro" | Which model to use |
| `llm_api_key` | None | API credentials |

### Environment Variables

```bash
# Google Gemini
export GEMINI_API_KEY="your-api-key"

# OpenAI
export OPENAI_API_KEY="your-api-key"

# Databricks
export DATABRICKS_TOKEN="your-token"
export DATABRICKS_HOST="https://your-instance.cloud.databricks.com"
```

## Supported LLM Providers

### Google Gemini
```python
agent = CatalogAgent(
    document_loader=loader,
    llm_model="gemini-pro",
    llm_api_key=os.getenv("GEMINI_API_KEY"),
)
```

### OpenAI
```python
agent = CatalogAgent(
    document_loader=loader,
    llm_model="gpt-4",
    llm_api_key=os.getenv("OPENAI_API_KEY"),
)
```

### Llama (via Together API)
```python
agent = CatalogAgent(
    document_loader=loader,
    llm_model="llama-2-70b",
    llm_api_key=os.getenv("TOGETHER_API_KEY"),
)
```

### Databricks
```python
agent = CatalogAgent(
    document_loader=loader,
    llm_model="dbrx-instruct",
    llm_api_key=os.getenv("DATABRICKS_TOKEN"),
)
```

## Prompt Engineering

### System Prompt (Knowledge-Base-Only)

Located in `src/llm/prompts.py`:

```python
SYSTEM_PROMPT_KB_ONLY = """You are a technical specialist for an industrial 
materials catalog. You answer questions EXCLUSIVELY based on provided documents.

CRITICAL CONSTRAINT: Never use your background knowledge."""
```

### Specification Prompt Template

```python
SPECIFICATION_PROMPT_TEMPLATE = """Based on these technical documents for 
material SAP {sap_code}, provide a concise summary of the most important specifications.

DOCUMENTS:
{documents_text}

Format your answer as:
1. Key Specifications: [bullet list]
2. Important Notes: [warnings/considerations]
3. Source Documents: [list which documents you used]"""
```

### Custom Prompts

To override prompts, edit `src/llm/prompts.py`:

```python
# Example: More concise specifications
CUSTOM_SPEC_PROMPT = """Summarize specs for SAP {sap_code} in 2-3 sentences maximum.
Only use information from:
{documents_text}"""
```

## Confidence Scoring

Confidence scores reflect answer quality:

| Score | Meaning | Conditions |
|-------|---------|-----------|
| 0.9-1.0 | Very High | All info clearly in documents |
| 0.7-0.89 | High | Most info in docs, minor extrapolation |
| 0.5-0.69 | Medium | Partial info, gaps exist |
| 0.3-0.49 | Low | Insufficient source material |
| <0.3 | Very Low | Information not available |

### Fallback Scoring

When LLM unavailable:
- Confidence = 0.7 (because no LLM validation)
- Falls to 0.3 if documents have gaps

## Testing

### Run Phase 4 Tests

```bash
# Just Phase 4 integration tests
pytest tests/test_agent.py::TestPhase4LLMIntegration -v

# All agent tests
pytest tests/test_agent.py -v

# Full suite
pytest -v
```

### Test Coverage

| Test | Purpose |
|------|---------|
| `test_llm_initialization` | Verify LLMClient created |
| `test_llm_summarization` | Verify LLM produces answers |
| `test_fallback_summarization` | Verify fallback works |
| `test_llm_confidence_score` | Verify confidence values |
| `test_source_documents_included` | Verify source tracking |
| `test_llm_error_fallback` | Verify graceful degradation |
| `test_query_routing_to_flow1` | Verify NLU integration |
| `test_document_concatenation` | Verify doc formatting |

## Common Issues & Solutions

### LLM API Key Not Found

```
WARNING: No API key provided. LLM operations will fail.
```

**Solution**: Set environment variable or pass `llm_api_key` parameter

```python
import os
agent = CatalogAgent(
    document_loader=loader,
    llm_api_key=os.getenv("GEMINI_API_KEY"),
)
```

### Unknown Provider Error

```
WARNING: Unknown provider for model gpt-3.5x
```

**Solution**: Use correct model name from `LLMClient.SUPPORTED_PROVIDERS`

### LLM Summarization Timeout

```
RuntimeError: LLM call failed: Request timed out
```

**Solution**: Increase timeout or reduce document size

```python
llm_client = LLMClient(
    model="gemini-pro",
    api_key=api_key,
    timeout=60,  # Increase from default 30
)
```

### Character Encoding Issues in Documents

**Issue**: Special characters (accents, symbols) corrupted in output

**Solution**: Ensure documents saved as UTF-8; LLMClient handles encoding

## Performance Notes

### Latency

- Fallback extraction: ~50-100ms
- LLM summarization: 1-5 seconds (depending on provider)
- Total query: 1-5.5 seconds with LLM

### Token Usage

- Short docs: 200-400 tokens
- Long docs: 1000-1500 tokens (limited)
- Confidence extraction: +50 tokens

### Cost Estimates (per query)

| Provider | Cost | Speed |
|----------|------|-------|
| Gemini (free tier) | $0 | 1-2s |
| OpenAI (gpt-4) | $0.03-0.06 | 2-3s |
| Llama (Together) | $0.001-0.002 | 1-2s |
| Databricks | Variable | 1-3s |

## Next Steps

### Phase 5: Deployment & Optimization
- Caching of frequently accessed documents
- Prompt caching strategies
- Load balancing across LLM providers
- API rate limiting and queuing
- Cost optimization

### Future Enhancements
- Multi-document RAG (retrieval-augmented generation)
- Vector embeddings for semantic search
- Document chunking strategies
- Fine-tuning on catalog-specific data
- Cross-material linking
- Change detection and index updates

## Troubleshooting

### Enable Debug Logging

```python
import logging

logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger("src.agent.catalog_agent")
logger.setLevel(logging.DEBUG)

# Now all debug messages will print
agent.initialize()
```

### Test LLM Directly

```python
from src.llm.llm_client import LLMClient

client = LLMClient(
    model="gemini-pro",
    api_key=os.getenv("GEMINI_API_KEY"),
)
client.initialize()

answer, confidence = client.summarize_specifications(
    documents_text="Example material spec...",
    sap_code="1102214",
)
print(f"Answer: {answer}")
print(f"Confidence: {confidence}")
```

## References

- [LLMClient Implementation](../../src/llm/llm_client.py)
- [Prompt Templates](../../src/llm/prompts.py)
- [CatalogAgent Code](../../src/agent/catalog_agent.py)
- [Phase 4 Tests](../../tests/test_agent.py#TestPhase4LLMIntegration)
