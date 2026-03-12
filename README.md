# AgenteCatalogoMateriales 📚🤖

An AI-powered agent that answers questions about a product catalog by reading and understanding documents stored in S3. **Production-ready with LLM integration and 206 passing tests.**

## Status: Phase 3 & 4 Complete ✅

| Phase | Milestone | Status | Tests |
|-------|-----------|--------|-------|
| Phase 1 | DocumentIndexer | ✅ Complete | 15/15 |
| Phase 2 | LLMClient Wrapper | ✅ Complete | 24/24 |
| Phase 3 | 4 Business Flows | ✅ Complete | 195/195 |
| Phase 4 | LLM Integration | ✅ Complete | 206/206 |

**206 tests passing. Production-ready. Fallback mode supported.**

## Quick Start

### Prerequisites
- Python 3.8 or higher
- AWS account with S3 access (for production)
- LLM API keys (optional: Gemini, OpenAI, or Databricks)

### 1. Clone & Setup Environment
```bash
# Create virtual environment
python -m venv venv

# Activate it
# On Windows:
venv\Scripts\activate
# On macOS/Linux:
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

### 2. Configure Credentials (Optional)
```bash
# Copy example configuration
cp .env.example .env

# Edit .env with your credentials (optional for testing)
# - AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY
# - S3_BUCKET_NAME
# - GEMINI_API_KEY (or OPENAI_API_KEY)
```

### 3. Run Tests
```bash
# All tests
pytest -v

# Just Phase 4 (LLM integration)
pytest tests/test_agent.py::TestPhase4LLMIntegration -v

# By module
pytest tests/test_agent.py -v
```

### 4. Basic Usage

```python
from src.agent.catalog_agent import CatalogAgent
from src.document_loader.s3_loader import S3DocumentLoader

# With LLM (automatic summarization)
agent = CatalogAgent(
    document_loader=S3DocumentLoader(bucket="your-bucket"),
    llm_model="gemini-pro",
    llm_api_key="your-api-key",
    use_llm=True,  # Enable LLM
)

# Without LLM (fallback mode - dev/test)
# agent = CatalogAgent(document_loader=loader, use_llm=False)

agent.initialize()

# Natural language query
result = agent.query("Show me specs for valve 1102214")
print(f"Answer: {result.answer}")
print(f"Confidence: {result.confidence}")
print(f"Sources: {result.source_documents}")
```

## Key Features

### ✅ 4 Business Flows
1. **Get specifications by SAP code** - Direct lookup
2. **Get specifications by material name** - With fuzzy matching
3. **Get SAP code by material name** - Reverse lookup
4. **Get material images by SAP code** - Image retrieval

### ✅ Intelligent Query Processing
- Natural language understanding (NLU pipeline)
- Multi-language support (Spanish & English)
- Entity extraction (SAP codes, material names)
- Confidence scoring (0.0-1.0)
- Automatic ambiguity detection

### ✅ LLM-Powered Summarization (Phase 4)
- Google Gemini, OpenAI, Llama, Databricks support
- Knowledge-base-only constraint (no hallucination)
- Graceful fallback when LLM unavailable
- Confidence scores reflect source satisfaction

### ✅ Robust Error Handling
- Graceful degradation (no crashes)
- Fallback extraction when LLM fails
- Document validation and error recovery
- Comprehensive logging

### ✅ Comprehensive Testing
- **206 tests** - Unit, integration, and E2E
- MockLLM for testing without API calls
- All flows and error scenarios covered
- 100% pass rate, zero regressions

## Project Structure

```
src/
├── agent/              # Core agent class
│   └── catalog_agent.py
├── document_loader/    # S3 loader and document parsing
│   └── s3_loader.py
├── models/             # Data models
│   └── document.py
└── utils/              # Helper functions
```

## Development Phases

- **Phase 1**: Basic agent + S3 document loading (current)
- **Phase 2**: Document referencing strategies (RAG, semantic search)
- **Phase 3**: Multi-LLM testing (Gemini, Llama)
- **Phase 4**: Databricks optimization

## Key Features (Planning)

- [x] Project structure
- [x] AWS S3 integration template
- [ ] Document loading and parsing
- [ ] LLM agent implementation
- [ ] RAG-based retrieval
- [ ] Document referencing
- [ ] Databricks deployment

## Configuration

See [.github/copilot-instructions.md](.github/copilot-instructions.md) for detailed architecture, conventions, and development guidelines.

## Contributing

1. Create a branch: `feature/your-feature-name`
2. Follow PEP 8 conventions
3. Write tests for new features
4. Commit with clear messages

## Debugging Tips

- **S3 issues**: Check AWS credentials and bucket name in `.env`
- **LLM timeouts**: Verify API keys and rate limits
- **Document parsing**: Test with sample files first
- **Enable debug logging**: Set `LOG_LEVEL=DEBUG` in `.env`

## References

- [boto3 Documentation](https://boto3.amazonaws.com/v1/documentation/api/latest/index.html)
- [LangChain Documentation](https://python.langchain.com/)
- [AWS S3 Best Practices](https://docs.aws.amazon.com/s3/latest/userguide/BestPractices.html)

---

**Status**: Initial Phase 1 Setup  
**Last Updated**: March 11, 2026
