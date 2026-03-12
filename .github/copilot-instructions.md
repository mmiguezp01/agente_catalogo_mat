# AgenteCatalogoMateriales - Workspace Instructions

## Project Overview

**AgenteCatalogoMateriales** is a Python-based AI agent that answers questions about a materials catalog by:
- Reading and indexing materials documentation from S3 (single source of truth)
- Leveraging LLMs (Gemini, Llama, etc.) as reasoning engines only—never relying on their background knowledge
- Parsing structured data (Excel index) and unstructured documents (PDF, Word, JPEG)
- Providing sourced answers with document references and embedded resources

### Core Principle
**The S3 knowledge base is the exclusive source of truth.** The agent:
- Must NOT perform internet searches
- Must NOT use LLM background knowledge for factual claims
- Must cite source documents for every answer
- Must gracefully handle ambiguous or missing material data

## S3 Knowledge Base Structure

### Folder Convention
Each material has a dedicated S3 folder following this naming pattern:
```
s3://bucket-name/
├── TablaMateriales.xlsx          # Master index file
├── 1102214 - Válvula seg.sup.…/  # SAP_CODE - Material Name
│   ├── specifications.pdf        # Technical specs
│   ├── datasheet.docx            # Product documentation
│   ├── prices.xlsx               # Pricing structure
│   ├── image_001.jpg             # Product image
│   └── image_002.jpg             # Alternative view
├── 2045001 - Motor AC 1.5 kW/
│   ├── technical_spec.pdf
│   ├── manual.docx
│   └── photos/
│       ├── front.jpg
│       └── side.jpg
└── 3001500 - Bearing Assembly/
    └── catalog.pdf
```

### Master Index File: TablaMateriales.xlsx
- **SAP_CODE**: Unique material identifier (e.g., "1102214")
- **Material_Name**: Full product name
- Optional columns: Category, Supplier, Date Updated, etc.
- Used to resolve material names to SAP codes and validate existence

### Supported Document Types per Folder
- **PDF**: Technical specifications, datasheets, manuals
- **DOCX**: Word documents with product information
- **XLSX**: Pricing tables, specification matrices
- **JPEG**: Product images, diagrams (metadata: Alt-text, description)

## Agent Query Flows

The agent supports **4 core flows**:

### Flow 1: Get Specifications by SAP Code
**Input**: SAP code (e.g., "1102214")  
**Output**: Summarized specs, source documents, S3 links  
**Process**:
1. Validate SAP code in TablaMateriales.xlsx
2. List material folder by SAP code
3. Parse all documents (PDF, DOCX, XLSX)
4. Extract and summarize specifications
5. Return citation with source file names and S3 URLs

### Flow 2: Get Specifications by Material Name
**Input**: Material name (e.g., "Válvula seg.sup.")  
**Output**: Same as Flow 1  
**Process**:
1. Search TablaMateriales.xlsx for material name match
2. If ambiguous (multiple matches), ask user to clarify
3. Resolve to SAP code, then proceed as Flow 1

### Flow 3: Get SAP Code by Material Name
**Input**: Material name (partial or full)  
**Output**: SAP code(s), material name clarification  
**Process**:
1. Query TablaMateriales.xlsx
2. Return all matching SAP codes
3. If ambiguous, clarify with user which variant they need

### Flow 4: Get Material Images by SAP Code
**Input**: SAP code  
**Output**: Image metadata (filename, S3 URL, embedded images)  
**Process**:
1. Validate SAP code exists
2. List JPEG/PNG files in material folder
3. Extract image metadata and generate S3 links
4. Optionally embed images in response

## Error Handling

| Scenario | Response |
|----------|----------|
| **SAP code not in index** | "SAP code XXXXX not found in material index. Available codes: [list]" |
| **Material name not found** | "No materials match 'query-text'. Did you mean: [suggestions]?" |
| **Ambiguous name** | "Found multiple matches for 'Motor': [1] Motor AC 1.5kW, [2] Motor DC 24V. Which one?" |
| **No documents for SAP** | "SAP code XXXXX exists but has no specifications available yet." |
| **Parsing error** | "Could not parse [filename]: [error detail]. Using partial information from other sources." |

### Implementation Phases
1. **Phase 1 (Current)**: Basic project structure, S3 connectivity, folder structure parsing
2. **Phase 2**: Excel index parser, file type parsers (PDF, DOCX, XLSX, JPEG)
3. **Phase 3**: Implement 4 query flows, retrieval logic, ambiguity handling
4. **Phase 4**: LLM integration for summarization and reasoning (Gemini, Llama, Databricks)
5. **Phase 5**: Deployment optimization, caching, performance tuning

## Development Setup

### Prerequisites
- Python 3.8+
- AWS credentials configured for S3 access
- LLM API keys (Gemini, OpenAI, or Databricks endpoint)

### Getting Started
```bash
# Create virtual environment
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# Install dependencies (to be created)
pip install -r requirements.txt
```

### Key Dependencies (Planned)
- `boto3` - S3 interactions
- `openpyxl` - Excel file parsing (TablaMateriales.xlsx)
- `PyPDF2` - PDF document extraction
- `python-docx` - Word document parsing
- `Pillow` - Image handling and metadata
- `langchain` or `llama-index` - LLM orchestration (Phase 4)
- `python-dotenv` - Environment variables
- Testing: `pytest`, `pytest-cov`

## Code Conventions

### Python Standards
- **Style**: PEP 8 compliant (use Black formatter, target 88 char line length)
- **Type Hints**: Use throughout for clarity
- **Docstrings**: Google-style for classes and methods

### Project Structure
```
AgenteCatalogoMateriales/
├── src/
│   ├── agent/              # Core agent class
│   │   ├── __init__.py
│   │   └── catalog_agent.py
│   ├── document_loader/    # S3 & document handling
│   │   ├── __init__.py
│   │   └── s3_loader.py
│   ├── models/             # Data models
│   │   ├── __init__.py
│   │   └── document.py
│   └── utils/              # Helper functions
│       └── __init__.py
├── tests/
├── notebooks/              # Exploration & experimentation
├── .env.example
├── requirements.txt
├── README.md
└── .github/
    └── copilot-instructions.md
```

### Class Design Patterns
- **Agent Class**: Encapsulate LLM configuration, document retriever, and query logic
- **Document Loader**: Abstract S3 interaction, support multiple document formats
- **Retriever**: Pluggable strategy pattern for document referencing methods

## S3 & Document Handling

### Best Practices
1. **Security**: Never hardcode AWS credentials; use IAM roles or environment variables
2. **Error Handling**: Handle S3 timeouts, missing buckets, and document parsing failures gracefully
3. **Batching**: Process large document sets in batches to avoid memory issues
4. **Caching**: Cache document embeddings/indices to reduce API calls

### Expected Document Formats
- **PDF**: Technical specs, datasheets (extract text via PyPDF2)
- **DOCX**: Product documentation (parse via python-docx)
- **XLSX**: Pricing, specs tables (TablaMateriales.xlsx + material-specific sheets)
- **JPEG/PNG**: Product images (extract metadata: filename, dimensions)

### Document Parsing Strategy
1. **PDF**: Extract all text, maintain structure, handle scanned/image PDFs gracefully
2. **DOCX**: Extract text, preserve formatting clues, handle tables
3. **XLSX**: Parse cell values, maintain relationships, extract key specs
4. **JPEG**: Extract EXIF metadata, store filename, generate S3 link
5. **Fallback**: If parsing fails, store raw metadata and log error

## LLM Integration Notes

### Knowledge-Base-Only Constraint
- **LLM Role**: Summarization and reasoning engine ONLY
- **Fact Verification**: ALL factual claims must reference S3 documents
- **Prompt Design**: Include explicit instructions: "Use ONLY the provided documents. Do not rely on background knowledge."
- **Source Tracking**: Log which documents were used for each answer
- **Verification**: Implement checks to ensure LLM responses cite sources

### Testing Multiple Models
- Keep LLM selection modular (config-based, not hardcoded)
- Test Gemini, Llama, and Databricks endpoints separately
- Track token usage and response latency for comparison
- Verify each model respects knowledge-base-only constraints

### Prompt Engineering
- Store prompts in template files (not hardcoded in classes)
- Include catalog context consistently in system messages
- Test prompt variations systematically
- Example system prompt: "You are a materials catalog expert. Answer questions ONLY based on the provided documents. If information is not in the documents, say so explicitly."

## Common Pitfalls & Solutions

| Problem | Prevention |
|---------|-----------|
| **S3 credential issues in Databricks** | Use workspace credentials or DAta Catalog secrets; test locally first |
| **Large documents exhaust token limits** | Chunk documents smartly; use vector embeddings for semantic search |
| **Agent hallucinating answers not in knowledge base** | Implement strict retrieval verification; log sources for each answer |
| **Slow document indexing** | Cache embeddings; use incremental updates for S3 changes |
| **Inconsistent document parsing** | Test parsers on real catalog samples early; handle edge cases |

## Development Workflow

### Before Starting Feature Work
1. Create a `.env` file from `.env.example`
2. Test S3 connection: `python scripts/test_s3_connection.py`
3. Run existing tests: `pytest`

### Git Conventions
- Branch naming: `feature/agent-retrieval`, `fix/s3-timeout`, `docs/architecture`
- Commit messages: Clear, present tense ("Add S3 document loader" not "Added")
- PR descriptions: Include what changed and why LLM strategy improved

### Debugging S3 + LLM Issues
- Enable boto3 debug logging: `boto3.set_stream_logger('')`
- Log LLM prompt/response for unexpected answers
- Use `pytest --pdb` for breakpoint debugging

## Suggested Next Steps

1. **Initialize project structure** (Phase 1)
2. **Create S3 document loader** with error handling
3. **Implement basic Agent class** with placeholder LLM responses
4. **Set up testing framework** for document processing
5. **Explore document referencing strategies** (RAG patterns, semantic search)
6. **Test with sample catalog data** before full deployment

## Contact & Questions

For specific implementation questions or patterns, refer to:
- AWS S3 + Python: [boto3 docs](https://boto3.amazonaws.com/v1/documentation/api/latest/index.html)
- LLM RAG patterns: LangChain or LlmaIndex documentation
- Databricks integration: Databricks documentation for your region

---

**Last Updated**: 2026-03-11  
**Status**: Initial setup - Phase 1 planning
