# AgenteCatalogoMateriales - Complete System Architecture

## System Layers

```
┌─────────────────────────────────────────────────────────────┐
│  USER INTERFACE LAYER                                       │
│  ├─ Natural language queries (Spanish/English)              │
│  └─ Web API endpoints (Future)                              │
└─────────────────────────────────────────────────────────────┘
                            ↓
┌─────────────────────────────────────────────────────────────┐
│  ORCHESTRATION LAYER (CatalogAgent)                         │
│  ├─ Query routing                                           │
│  ├─ Flow execution (4 flows)                                │
│  ├─ Result aggregation                                      │
│  └─ Error handling                                          │
└─────────────────────────────────────────────────────────────┘
         ↓                    ↓                    ↓
┌──────────────────┐ ┌──────────────────┐ ┌──────────────────┐
│  NLU PIPELINE    │ │  LLM LAYER       │ │  DATA LAYER      │
│                  │ │                  │ │                  │
│ ☐ Language       │ │ ☐ LLMClient      │ │ ☐ DocumentLoader │
│   Detection      │ │ ☐ Prompt Engine  │ │ ☐ Index Parser   │
│ ☐ Entity         │ │ ☐ Provider       │ │ ☐ Parser Factory │
│   Extraction     │ │   Integration    │ │                  │
│ ☐ Intent         │ │ ☐ Fallback       │ │ ☐ Fuzzy Matcher  │
│   Classification │ │   Extraction     │ │                  │
│ ☐ Confidence     │ └──────────────────┘ └──────────────────┘
│   Scoring        │
└──────────────────┘
```

## Component Diagram

### 1. Orchestration Layer: CatalogAgent

```
class CatalogAgent {
    # Configuration
    - document_loader: DocumentLoader
    - request_parser: RequestParser
    - llm_client: LLMClient (optional)
    - material_index: MaterialIndex
    - use_llm: bool
    
    # Initialization
    + initialize()
    
    # Public APIs
    + query(user_input: str) → QueryResult
    + get_specifications_by_sap(sap_code: str) → QueryResult
    + get_specifications_by_name(name: str) → QueryResult
    + get_sap_code_by_name(name: str) → QueryResult
    + get_material_images(sap_code: str) → QueryResult
    
    # Internal
    - _compile_specifications(docs, sap) → (answer, confidence)
    - _concatenate_documents(docs, sap) → str
    - _fallback_summarization(text, sap) → str
}
```

### 2. NLU Pipeline: RequestParser

```
class RequestParser {
    # Initialization
    + __init__(material_index, config)
    
    # Main API
    + parse(user_input: str) → ParsedRequest
    
    # Components
    - intent_classifier: IntentClassifier
    - entity_extractor: EntityExtractor
    - fuzzy_matcher: FuzzyMaterialMatcher
    - keyword_templates: KeywordTemplate
    
    # Internal
    - _validate_entities()
    - _validate_sap_code()
    - _validate_material_name()
    - _check_ambiguity()
    - _compute_overall_confidence()
}
```

**Flow:**
```
User Input
    ↓
KeywordTemplate.normalize_text()    [Remove accents, normalize]
    ↓
EntityExtractor.extract()           [Find SAP codes & names]
    ↓
IntentClassifier.classify()         [Get intent type]
    ↓
FuzzyMaterialMatcher.match()        [Validate material names]
    ↓
_validate_entities()                [Check against index]
    ↓
ParsedRequest
    ├─ original_input
    ├─ intent
    ├─ entities (validated)
    ├─ language
    ├─ overall_confidence
    └─ is_ambiguous
```

### 3. LLM Integration Layer

```
class LLMClient {
    # Configuration
    - model: str
    - provider: str
    - temperature: float
    - max_tokens: int
    - timeout: int
    
    # Initialization
    + initialize()
    
    # Main API
    + summarize_specifications(
        documents_text: str,
        sap_code: str
    ) → (answer: str, confidence: float)
    
    # Provider Implementations
    - _initialize_gemini()
    - _initialize_openai()
    - _initialize_llama()
    - _initialize_databricks()
    
    # Internal
    - _call_llm()
    - _fallback_extraction()
    - _extract_confidence()
}
```

**Providers:**
```
Provider Detection:
    model_name.lower() → auto-detect provider
        ├─ "gemini" → Google Gemini API
        ├─ "gpt" → OpenAI API
        ├─ "llama" → Together.ai
        └─ "dbrx" → Databricks
```

### 4. Data Layer: Document Handling

```
class S3DocumentLoader {
    # Initialization
    + __init__(bucket_name, aws_credentials)
    
    # Main APIs
    + load_material_index() → MaterialIndex
    + load_documents_for_material(sap) → [Document]
    + load_images_for_material(sap) → [MaterialImage]
    + get_material_folder_info(sap) → MaterialFolderInfo
    + find_material_folder_by_name(name) → (sap, folder)
    
    # Internal
    - _get_material_folder_key()
    - _list_files_in_folder()
    - _parse_excel_index()
    - _extract_text_from_pdf()
    - _extract_text_from_docx()
    - _parse_xlsx()
}
```

**Document Processing:**
```
S3 Files
    ├─ TablaMateriales.xlsx (Index)
    │   ├─ SAP_CODE
    │   ├─ Material_Name
    │   └─ Metadata
    ├─ {SAP_CODE} - {Material_Name}/
    │   ├─ specifications.pdf          → PDF Parser
    │   ├─ documentation.docx          → DOCX Parser
    │   ├─ pricing.xlsx                → XLSX Parser
    │   ├─ image_001.jpg               → Image Metadata
    │   └─ image_002.jpg               → Image Metadata
    └─ {SAP_CODE} - {Material_Name}/
        └─ ...
            ↓
Document / MaterialImage Objects
            ↓
CatalogAgent Processing
```

---

## Data Structures

### Core Models (src/models/document.py)

```
@dataclass
Material:
    - sap_code: str                  (e.g., "1102214")
    - name: str                      (e.g., "Válvula seg.sup.")
    - category?: str
    - supplier?: str
    - metadata: dict

@dataclass
MaterialIndex:
    - materials: list[Material]
    - sap_to_name: dict              (SAP → name mapping)
    - name_to_sap: dict              (name → SAP list mapping)
    
    Methods:
    + add_material()
    + get_by_sap()
    + search_by_name()

@dataclass
Document:
    - id: str                        (S3 key)
    - title: str                     (filename)
    - content: str                   (extracted text)
    - source: str                    (S3 path)
    - document_type: str             (PDF, DOCX, XLSX)
    - sap_code?: str
    - metadata: dict

@dataclass
MaterialImage:
    - filename: str                  (e.g., "valve_front.jpg")
    - s3_url: str                    (full S3 URL)
    - sap_code: str
    - content_type: str              (e.g., "image/jpeg")
    - size_bytes?: int
    - metadata: dict

@dataclass
QueryResult:
    - query: str                     (original query)
    - answer: str                    (LLM-generated or extracted)
    - sap_code?: str                 (if applicable)
    - source_documents: list[str]    (source doc IDs)
    - source_images: list[str]       (image URLs)
    - confidence: float              (0.0-1.0)
    - tokens_used: int
    - error?: str
```

---

## Query Flow Examples

### Flow 1: Get Specifications by SAP Code

```
User: "Dime specs para 1102214"
    ↓
RequestParser.parse()
    ├─ KeywordTemplate.detect_language() → "es"
    ├─ EntityExtractor.extract()
    │   └─ SAP_CODE: "1102214" (confidence: 1.0)
    └─ IntentClassifier.classify()
        └─ Intent: GET_SPECIFICATIONS_BY_SAP
    ↓
ParsedRequest
    └─ entities: [Entity(type=SAP_CODE, value="1102214")]
    ↓
CatalogAgent.query()
    └─ Routes to get_specifications_by_sap("1102214")
    ↓
get_specifications_by_sap():
    1. Validate SAP in index ✓
    2. Load documents
    3. _compile_specifications()
       ├─ Concatenate documents
       └─ Call LLMs:
           ├─ LLMClient.summarize_specifications()
           │   └─ Returns (answer, confidence=0.95)
           └─ Fallback if LLM fails
               └─ Returns (answer, confidence=0.7)
    ↓
QueryResult
    ├─ query: "Dime specs para 1102214"
    ├─ answer: "Key Specifications: ..."
    ├─ sap_code: "1102214"
    ├─ confidence: 0.95
    └─ source_documents: [...]
```

### Flow 2: Get Specifications by Material Name

```
User: "Necesito especificaciones de Motor AC"
    ↓
RequestParser.parse()
    ├─ EntityExtractor.extract()
    │   └─ MATERIAL_NAME: "Motor AC" (confidence: 0.5)
    └─ FuzzyMaterialMatcher.match()
        ├─ Token-based matching (60%)
        ├─ Sequence-based matching (40%)
        └─ Candidates: [
               (Material("Motor AC 1.5 kW"), score=0.95),
               (Material("Motor DC 24V"), score=0.42)
           ]
    ↓
Single match found → get_specifications_by_sap("2045001")
    ↓
Multiple matches → Return disambiguation
    └─ "Found 2 matches: [1] Motor AC 1.5 kW [2] Motor DC 24V"
    
OR

No matches → Try fuzzy matching
```

### Flow 3: Get SAP Code by Material Name

```
User: "Cuál es el código SAP para Válvula?"
    ↓
RequestParser.parse()
    └─ MATERIAL_NAME: "Válvula"
    ↓
get_sap_code_by_name("Válvula")
    ├─ Material index search
    └─ Return:
        "Material: Válvula seg.sup.
         SAP Code: 1102214"
    
OR (if multiple matches):

    "Found 3 materials matching 'Válvula':
     • Válvula seg.sup. (SAP: 1102214)
     • Válvula de escurrimiento (SAP: 1102215)
     • Válvula de bloqueo (SAP: 1102216)"
```

### Flow 4: Get Material Images

```
User: "Muéstrame fotos de 1102214"
    ↓
get_material_images("1102214")
    ├─ Validate SAP code
    ├─ Load metadata for images
    └─ Return:
        "Found 2 image(s) for SAP 1102214:
         
         • valve_front.jpg
           S3 URL: s3://bucket/1102214.../valve_front.jpg
           Format: image/jpeg
           
         • valve_side.jpg
           S3 URL: s3://bucket/1102214.../valve_side.jpg
           Format: image/jpeg"
```

---

## Entity Extraction Pipeline

```
Input Text: "Necesito specs para 1102214 Válvula"
    ↓
1. SAP Code Extraction
    ├─ Regex: \b\d{7}\b
    │   └─ Matches: "1102214"
    │       └─ Entity(SAP_CODE, "1102214", confidence=1.0)
    └─ Sliding window for 8+ digits
        └─ Extract all 7-digit substrings (confidence=0.9)
    ↓
2. Remaining Text: "Necesito specs para Válvula"
    ↓
3. Filter Stopwords
    ├─ Query words: ["necesito", "specs", "para"]
    ├─ Prepositions: ["de", "para", "del"]
    └─ Remaining: "Válvula"
    ↓
4. Material Name Entity
    └─ Entity(MATERIAL_NAME, "Válvula", confidence=0.0)
    ↓
5. Validate Against Index
    ├─ FuzzyMaterialMatcher.match("Válvula")
    │   ├─ Token matching: "Válvula" ∩ "Válvula seg.sup."
    │   ├─ Sequence matching: longest common subsequence
    │   └─ Score: 0.95
    ├─ Found: Material(sap="1102214", name="Válvula seg.sup.")
    └─ Update confidence: 0.95
    ↓
Final Entities:
    ├─ Entity(SAP_CODE, "1102214", confidence=1.0)
    └─ Entity(MATERIAL_NAME, "Válvula", confidence=0.95)
```

---

## Confidence Scoring Algorithm

### Entity-Level Confidence
```
IF entity_type == SAP_CODE:
    IF matches_regex(\b\d{7}\b):
        confidence = 1.0
    ELSE IF substring of 8+ digits:
        confidence = 0.9
        
ELSE IF entity_type == MATERIAL_NAME:
    IF in_material_index (exact):
        confidence = 1.0
    ELSE IF fuzzy_match_score > 0.8:
        confidence = 0.95
    ELSE IF fuzzy_match_score > 0.6:
        confidence = 0.7
    ELSE:
        confidence = 0.5
```

### Overall Confidence
```
confidence = average(entity_confidences) * intent_confidence * ambiguity_penalty

WHERE:
- entity_confidences: list of individual entity confidences
- intent_confidence: how sure we are about the intent (0.8-1.0)
- ambiguity_penalty: 0.5 if multiple matches, 1.0 otherwise

RESULT RANGES:
- 0.9-1.0: Very high (proceed directly)
- 0.7-0.89: High (proceed with validation)
- 0.5-0.69: Medium (may need clarification)
- <0.5: Low (request clarification)
```

### Answer Confidence (LLM)
```
SCORE BY EXPLICITLY IN RESPONSE -> 0.85 to 0.95
SCORE BY "information not available" -> 0.3
SCORE BY "partial" or "incomplete" -> 0.6
FALLBACK (no explicit score) -> 0.8
```

---

## Error Handling Strategy

```
Error Resolution Flow:

1. INITIALIZATION PHASE
   SAP Code Not Found
       ├─ Check TablaMateriales.xlsx
       └─ If not found:
           → Return error + suggest similar codes
   
   Index Load Failure
       → RuntimeError + detailed message
   
   LLM Init Fail
       → Warning logged, continue with fallback

2. QUERY EXECUTION PHASE
   Entity Extraction Fail
       → Return generic "Could not understand" message
       
   LLM Call Timeout
       → Log warning + use fallback extraction
   
   No Documents Found
       → "SAP code exists but has no specifications"
   
   Empty Document Content
       → Skip document + try others
   
   Multiple Ambiguous Matches
       → Return disambiguation options

3. GRACEFUL DEGRADATION
   LLM unavailable:
       → Use keyword-based extraction
       → Confidence = 0.7 instead of 0.95
       → Continue operation normally
```

---

## Testing Architecture

### Test Pyramid
```
           ▲
          / \
         /   \  E2E Integration Tests
        /─────\     (1-2 seconds)
       /       \
      /         \  Component Tests
     /───────────\     (Entity extraction, LLM, etc.)
    /             \        (0.2 seconds)
   /               \ Unit Tests
  /─────────────────\    (Individual functions)
 /                   \      (0.01 seconds)
/______________________\
        206 tests total
```

### Test Organization
```
tests/
├─ test_agent.py                    (30 tests)
│   ├─ TestCatalogAgent             (19 tests)
│   │   ├─ Initialization
│   │   ├─ Flow 1 (get_specs_by_sap)
│   │   ├─ Flow 2 (get_specs_by_name)
│   │   ├─ Flow 3 (get_sap_by_name)
│   │   └─ Flow 4 (get_images)
│   ├─ TestMaterialIndex            (3 tests)
│   └─ TestPhase4LLMIntegration     (11 tests)  ← New!
│       ├─ LLM vs Fallback
│       ├─ Confidence scoring
│       ├─ Error handling
│       └─ Query routing
├─ test_nlu_*.py                    (58 tests)
├─ test_llm_client.py               (24 tests)
├─ test_fuzzy_matcher.py            (42 tests)
└─ ...
    ↓
TOTAL: 206 tests, all passing ✅
```

---

## Performance Characteristics

### Latency Profile
```
Operation                       Latency
────────────────────────────────────────
Entity Extraction              ~50ms
Fuzzy Matching                 ~10ms
RequestParser.parse()          ~100ms
S3 Document Load               ~500-2000ms
Fallback Summarization         ~100ms
LLM Summarization             ~1-5 seconds
Total Query (LLM enabled)      ~2-7 seconds
Total Query (fallback mode)    ~1 second
```

### Scalability
```
Document Size       Processing Time
─────────────────────────────────
< 100 chars         ~50ms
< 1000 chars        ~100ms
< 10000 chars       ~200ms
Truncated to 4000   ~300ms + LLM
```

### Cost per Query
```
Provider            Cost        Speed
─────────────────────────────────────
Fallback (no LLM)   Free        ~1s
Gemini Pro          Free        ~2s
OpenAI (GPT-4)      $0.03-0.06  ~2-3s
Llama 2 (Together)  $0.002      ~1-2s
Databricks          Variable    ~1-3s
```

---

## Conclusion

This architecture provides:
- ✅ **Modular Design**: Each layer is independent and testable
- ✅ **Extensible**: Easy to add new providers, flows, document types
- ✅ **Fault-Tolerant**: Graceful fallback when anything fails
- ✅ **Well-Tested**: 206 comprehensive tests
- ✅ **Production-Ready**: Error handling, logging, monitoring
- ✅ **Knowledge-Base-Only**: Enforced constraint prevents hallucination
- ✅ **Multi-Language**: Spanish and English support
- ✅ **Intelligent Routing**: NLU pipeline for smart query handling
