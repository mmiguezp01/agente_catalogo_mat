"""Core catalog agent for answering product questions."""

import logging
import re
from typing import Optional

from ..cache.cache_manager import CacheManager
from ..document_loader.s3_loader import DocumentLoader
from ..llm.llm_client import LLMClient
from ..models.document import (
    Document,
    Material,
    MaterialImage,
    MaterialIndex,
    QueryResult,
)
from ..nlu.request_parser import RequestParser
from ..nlu.models import ParsedRequest, EntityType

logger = logging.getLogger(__name__)


class CatalogAgent:
    """Main agent for answering questions about the product catalog.
    
    The agent uses a document loader to retrieve materials and documents
    from S3, then uses an LLM to generate answers based exclusively on
    the knowledge base (never on background knowledge).
    
    Implements 4 core flows:
    1. Get specifications by SAP code
    2. Get specifications by material name
    3. Get SAP code by material name
    4. Get material images by SAP code
    
    Integrated with NLU pipeline (RequestParser) for intelligent query
    routing and entity extraction.
    
    Args:
        document_loader: Document loader instance (e.g., S3DocumentLoader)
        llm_model: LLM model name (e.g., "gemini-pro", "llama-2")
        llm_api_key: API key for the LLM service
    """

    def __init__(
        self,
        document_loader: DocumentLoader,
        llm_model: str = "gemini-pro",
        llm_api_key: Optional[str] = None,
        use_llm: bool = True,
        enable_caching: bool = True,
        cache_max_size_mb: int = 100,
    ):
        """Initialize the catalog agent.
        
        Args:
            document_loader: Document loader for S3 operations
            llm_model: LLM model to use for summarization
            llm_api_key: API key for LLM service
            use_llm: Whether to use LLM for summarization (default True)
            enable_caching: Whether to enable multi-level caching (default True)
            cache_max_size_mb: Maximum cache size in MB (default 100)
        """
        self.document_loader = document_loader
        self.use_llm = use_llm
        self.material_index: Optional[MaterialIndex] = None
        self.request_parser: Optional[RequestParser] = None
        self.llm_client: Optional[LLMClient] = None
        self.is_initialized = False
        
        # Initialize cache (Phase 5 optimization)
        self.cache: Optional[CacheManager] = None
        if enable_caching:
            self.cache = CacheManager(
                max_size_mb=cache_max_size_mb,
                max_entries=1000,
            )
        
        # Initialize LLM client if enabled
        if use_llm:
            self.llm_client = LLMClient(
                model=llm_model,
                api_key=llm_api_key,
            )

        logger.info(
            f"Initialized CatalogAgent with model: {llm_model}, "
            f"use_llm: {use_llm}, caching: {enable_caching}"
        )

    def initialize(self) -> None:
        """Load and index materials from the document loader.
        
        This loads the TablaMateriales.xlsx index and prepares the agent
        for queries. Must be called before querying.
        
        Also initializes the LLM client if enabled.
        
        Raises:
            RuntimeError: If index loading fails
        """
        try:
            logger.info("Initializing agent - loading material index...")
            self.material_index = (
                self.document_loader.load_material_index()
            )
            
            if not self.material_index:
                raise RuntimeError("Failed to load material index")
            
            # Initialize RequestParser with loaded index
            self.request_parser = RequestParser(self.material_index)
            
            # Initialize LLM client if enabled
            if self.use_llm and self.llm_client:
                logger.info("Initializing LLM client...")
                try:
                    self.llm_client.initialize()
                except Exception as e:
                    logger.warning(
                        f"Failed to initialize LLM: {e}. "
                        f"Will use fallback summarization."
                    )
                    # Continue without LLM - will use fallback extraction
            
            self.is_initialized = True
            logger.info(
                f"✓ Agent initialized with {len(self.material_index)} "
                f"materials"
            )
        except Exception as e:
            logger.error(f"Failed to initialize agent: {e}")
            raise RuntimeError(f"Agent initialization failed: {e}")

    # --- Query Flow 1: Get specifications by SAP code ---

    def query(self, user_query: str) -> QueryResult:
        """Process a user query and route it to the appropriate flow.
        
        Uses the RequestParser (NLU pipeline) to understand the user's intent
        and extract parameters, then routes to the appropriate flow.
        
        Args:
            user_query: User's natural language query
            
        Returns:
            QueryResult with answer and metadata
            
        Raises:
            RuntimeError: If agent not initialized
        """
        if not self.is_initialized or not self.request_parser:
            raise RuntimeError(
                "Agent not initialized. Call initialize() first."
            )

        logger.info(f"Processing query: '{user_query}'")

        # Parse the query
        parsed_request: ParsedRequest = self.request_parser.parse(user_query)
        logger.debug(f"Parsed request: {parsed_request}")

        # Route based on intent
        if parsed_request.error_message:
            return QueryResult(
                query=user_query,
                answer="Could not understand your query. Please try again.",
                error=parsed_request.error_message,
            )

        # Get entities from parsed request
        sap_entity = parsed_request.get_entity_by_type(EntityType.SAP_CODE)
        name_entity = parsed_request.get_entity_by_type(
            EntityType.MATERIAL_NAME
        )

        # Route to appropriate flow based on extracted entities
        if sap_entity:
            logger.debug(f"Routing to Flow 1: SAP code = {sap_entity.value}")
            return self.get_specifications_by_sap(sap_entity.value)
        elif name_entity:
            logger.debug(
                f"Routing to Flow 2: Material name = {name_entity.value}"
            )
            return self.get_specifications_by_name(name_entity.value)
        else:
            return QueryResult(
                query=user_query,
                answer=(
                    "Could not extract product SAP code or name from query. "
                    "Please provide either a SAP code (e.g., '1102214') or "
                    "material name (e.g., 'Válvula de seguridad')."
                ),
                error="Missing required entities",
            )

    # --- Query Flow 1: Get specifications by SAP code ---

    def get_specifications_by_sap(self, sap_code: str) -> QueryResult:
        """Get material specifications by SAP code.
        
        Flow 1: Get Specifications by SAP Code
        
        Uses LLM (Phase 4) for intelligent summarization of specifications.
        
        Args:
            sap_code: Material SAP code (e.g., "1102214")
            
        Returns:
            QueryResult with specifications, sources, and S3 links
            
        Raises:
            RuntimeError: If agent not initialized
        """
        if not self.is_initialized:
            raise RuntimeError(
                "Agent not initialized. Call initialize() first."
            )

        logger.info(f"Flow 1: Getting specs for SAP {sap_code}")

        # Validate SAP code exists in index
        if not self.material_index or \
                not self.material_index.get_by_sap(sap_code):
            error_msg = self._format_sap_not_found_error(sap_code)
            logger.warning(error_msg)
            return QueryResult(
                query=f"Get specifications for SAP {sap_code}",
                answer=error_msg,
                sap_code=sap_code,
                error=error_msg,
            )

        # Load documents for this material (with cache, Phase 5)
        documents = None
        if self.cache:
            documents = self.cache.get_document(sap_code)
        
        if documents is None:
            documents = self.document_loader.load_documents_for_material(
                sap_code
            )
            if documents and self.cache:
                self.cache.set_document(sap_code, documents)
        
        if not documents:
            error_msg = (
                f"SAP code {sap_code} exists but has no specifications "
                f"available yet."
            )
            logger.warning(error_msg)
            return QueryResult(
                query=f"Get specifications for SAP {sap_code}",
                answer=error_msg,
                sap_code=sap_code,
                error=error_msg,
            )

        # Compile specifications (with LLM if available)
        answer, confidence = self._compile_specifications(documents, sap_code)

        result = QueryResult(
            query=f"Get specifications for SAP {sap_code}",
            answer=answer,
            sap_code=sap_code,
            source_documents=[doc.id for doc in documents],
            confidence=confidence,
        )

        logger.debug(f"Query result: {result}")
        return result

    # --- Query Flow 2: Get specifications by material name ---

    def get_specifications_by_name(self, material_name: str) -> QueryResult:
        """Get material specifications by material name.
        
        Flow 2: Get Specifications by Material Name
        
        Args:
            material_name: Full or partial material name
            
        Returns:
            QueryResult with specifications, or disambiguation if needed
            
        Raises:
            RuntimeError: If agent not initialized
        """
        if not self.is_initialized:
            raise RuntimeError(
                "Agent not initialized. Call initialize() first."
            )

        logger.info(f"Flow 2: Getting specs for material '{material_name}'")

        # Search for matching materials (with cache, Phase 5)
        if not self.material_index:
            return QueryResult(
                query=f"Get specifications for {material_name}",
                answer="Material index not loaded.",
                error="Material index not loaded.",
            )

        # Check cache first
        matches = None
        if self.cache:
            matches = self.cache.get_index_search(material_name)
        
        if matches is None:
            matches = self.material_index.search_by_name(material_name)
            if matches and self.cache:
                self.cache.set_index_search(material_name, matches)

        if not matches:
            error_msg = (
                f"No materials match '{material_name}'. "
                f"Check your spelling or use the full material name."
            )
            logger.warning(error_msg)
            return QueryResult(
                query=f"Get specifications for {material_name}",
                answer=error_msg,
                error=error_msg,
            )

        if len(matches) > 1:
            # Ambiguous - ask user to clarify
            disambiguation = (
                f"Found {len(matches)} matches for '{material_name}'. "
                f"Please clarify which one:\n"
            )
            for i, mat in enumerate(matches, 1):
                disambiguation += (
                    f"[{i}] {mat.name} (SAP: {mat.sap_code})\n"
                )

            logger.info(f"Ambiguous query - {len(matches)} matches")
            return QueryResult(
                query=f"Get specifications for {material_name}",
                answer=disambiguation,
                error="Ambiguous material name",
            )

        # Unambiguous match - get specs for this material
        material = matches[0]
        logger.info(
            f"✓ Resolved to SAP {material.sap_code}: {material.name}"
        )
        return self.get_specifications_by_sap(material.sap_code)

    # --- Query Flow 3: Get SAP code by material name ---

    def get_sap_code_by_name(self, material_name: str) -> QueryResult:
        """Get SAP code(s) for a material by name.
        
        Flow 3: Get SAP Code by Material Name
        
        Args:
            material_name: Full or partial material name
            
        Returns:
            QueryResult with SAP code(s)
            
        Raises:
            RuntimeError: If agent not initialized
        """
        if not self.is_initialized:
            raise RuntimeError(
                "Agent not initialized. Call initialize() first."
            )

        logger.info(f"Flow 3: Finding SAP code for '{material_name}'")

        if not self.material_index:
            return QueryResult(
                query=f"Get SAP code for {material_name}",
                answer="Material index not loaded.",
                error="Material index not loaded.",
            )

        matches = self.material_index.search_by_name(material_name)

        if not matches:
            error_msg = f"No materials match '{material_name}'."
            logger.warning(error_msg)
            return QueryResult(
                query=f"Get SAP code for {material_name}",
                answer=error_msg,
                error=error_msg,
            )

        if len(matches) == 1:
            answer = (
                f"Material: {matches[0].name}\n"
                f"SAP Code: {matches[0].sap_code}"
            )
            return QueryResult(
                query=f"Get SAP code for {material_name}",
                answer=answer,
                sap_code=matches[0].sap_code,
            )

        # Multiple matches
        answer = f"Found {len(matches)} materials matching '{material_name}':\n"
        sap_codes = []
        for material in matches:
            answer += f"• {material.name} (SAP: {material.sap_code})\n"
            sap_codes.append(material.sap_code)

        return QueryResult(
            query=f"Get SAP code for {material_name}",
            answer=answer,
            sap_code=sap_codes[0] if len(sap_codes) == 1 else None,
        )

    # --- Query Flow 4: Get material images ---

    def get_material_images(self, sap_code: str) -> QueryResult:
        """Get images for a material by SAP code.
        
        Flow 4: Get Material Images by SAP Code
        
        Args:
            sap_code: Material SAP code
            
        Returns:
            QueryResult with image metadata and S3 URLs
            
        Raises:
            RuntimeError: If agent not initialized
        """
        if not self.is_initialized:
            raise RuntimeError(
                "Agent not initialized. Call initialize() first."
            )

        logger.info(f"Flow 4: Getting images for SAP {sap_code}")

        # Validate SAP code
        if not self.material_index or \
                not self.material_index.get_by_sap(sap_code):
            error_msg = self._format_sap_not_found_error(sap_code)
            return QueryResult(
                query=f"Get images for SAP {sap_code}",
                answer=error_msg,
                sap_code=sap_code,
                error=error_msg,
            )

        # Load images
        images = self.document_loader.load_images_for_material(sap_code)

        if not images:
            answer = f"No images found for SAP code {sap_code}."
            return QueryResult(
                query=f"Get images for SAP {sap_code}",
                answer=answer,
                sap_code=sap_code,
            )

        # Format response with image metadata
        answer = (
            f"Found {len(images)} image(s) for SAP {sap_code}:\n\n"
        )
        for image in images:
            answer += (
                f"• {image.filename}\n"
                f"  S3 URL: {image.s3_url}\n"
                f"  Format: {image.content_type}\n"
            )
            if image.metadata:
                answer += f"  Metadata: {image.metadata}\n"
            answer += "\n"

        result = QueryResult(
            query=f"Get images for SAP {sap_code}",
            answer=answer,
            sap_code=sap_code,
            source_images=[img.s3_url for img in images],
        )

        logger.debug(f"Found {len(images)} images")
        return result

    # --- Helper methods ---

    def _compile_specifications(
        self, documents: list[Document], sap_code: str
    ) -> tuple[str, float]:
        """Compile specifications from documents using LLM or fallback.
        
        Phase 4: Uses LLMClient for intelligent summarization when available.
        Falls back to smart sentence extraction if LLM unavailable.
        
        Args:
            documents: List of Document objects
            sap_code: SAP code (for reference)
            
        Returns:
            Tuple of (answer_text, confidence_score)
        """
        if not documents:
            return "[No documents available]", 0.0

        # Concatenate document contents
        documents_text = self._concatenate_documents(documents, sap_code)

        # Check LLM response cache first (Phase 5)
        if self.cache:
            cached_response = self.cache.get_llm_response(sap_code)
            if cached_response:
                logger.debug(f"LLM cache hit for SAP {sap_code}")
                return cached_response
        
        # Use LLM if available
        if self.use_llm and self.llm_client:
            try:
                logger.debug(f"Using LLM for SAP {sap_code} summarization")
                answer, confidence = self.llm_client.summarize_specifications(
                    documents_text=documents_text,
                    sap_code=sap_code,
                )
                # Cache LLM response (Phase 5)
                if self.cache:
                    self.cache.set_llm_response(sap_code, answer, confidence)
                return answer, confidence
            except Exception as e:
                logger.warning(
                    f"LLM summarization failed for SAP {sap_code}: {e}. "
                    f"Using fallback."
                )
                # Fall through to fallback below
        
        # Fallback: Extract key information without LLM
        logger.debug(f"Using fallback summarization for SAP {sap_code}")
        answer = self._fallback_summarization(documents_text, sap_code)
        confidence = 0.7  # Lower confidence without LLM validation
        
        return answer, confidence

    def _concatenate_documents(
        self, documents: list[Document], sap_code: str
    ) -> str:
        """Concatenate documents with clear separation.
        
        Args:
            documents: List of Document objects
            sap_code: SAP code (for reference)
            
        Returns:
            Concatenated document text
        """
        result = f"Material: SAP {sap_code}\n"
        result += "=" * 60 + "\n\n"
        
        for doc in documents:
            result += f"SOURCE: {doc.title}\n"
            result += f"Type: {doc.document_type}\n"
            result += f"Path: {doc.source}\n"
            result += "-" * 40 + "\n"
            result += doc.content
            result += "\n" + "=" * 60 + "\n\n"
        
        return result

    def _fallback_summarization(self, documents_text: str, sap_code: str) -> str:
        """Fallback summarization when LLM unavailable.
        
        Args:
            documents_text: Concatenated document text
            sap_code: SAP code (for context)
            
        Returns:
            Summarized text
        """
        answer = f"Specifications for SAP {sap_code}:\n\n"
        
        # Extract key sentences
        sentences = self._extract_key_sentences(documents_text, max_sentences=8)
        
        if sentences:
            answer += " ".join(sentences)
        else:
            # Last resort: first 800 chars
            answer += documents_text[:800]
        
        answer += "\n\n[Summary extracted from documentation]"
        
        return answer

    def _summarize_document_content(self, content: str) -> str:
        """Removed - use _compile_specifications() with LLM instead."""
        pass

    def _extract_key_sentences(
        self, text: str, max_sentences: int = 5
    ) -> list[str]:
        """Extract key sentences from text.
        
        Identifies sentences with technical information, features,
        specifications, and numerical values.
        
        Args:
            text: Input text
            max_sentences: Maximum number of sentences to extract
            
        Returns:
            List of key sentences
        """
        # Split into sentences (simple heuristic)
        sentences = re.split(r'[.!?]\s+', text)
        sentences = [s.strip() for s in sentences if s.strip()]

        # Identify key sentences
        key_keywords = [
            'especificación', 'especificacion', 'specification', 
            'spec', 'dimension', 'dimensión', 'material', 'temperature',
            'temperatura', 'presión', 'pressure', 'weight', 'peso',
            'voltaje', 'voltage', 'corriente', 'current', 'potencia',
            'power', 'característica', 'feature', 'characteristic',
        ]

        key_sentences = []
        for i, sentence in enumerate(sentences):
            score = 0
            
            # Keywords check
            sentence_lower = sentence.lower()
            for keyword in key_keywords:
                if keyword in sentence_lower:
                    score += 2
            
            # Numerical values check (likely specs)
            if re.search(r'\d+[\.,]\d+|\d+\s*[a-zA-Z]', sentence):
                score += 1
            
            # First sentence of each paragraph
            if i == 0:
                score += 1
            
            if score > 0:
                key_sentences.append((score, sentence))

        # Sort by score and take top sentences
        key_sentences.sort(key=lambda x: x[0], reverse=True)
        result = [s[1] for s in key_sentences[:max_sentences]]
        
        return result

    def _format_sap_not_found_error(self, sap_code: str) -> str:
        """Format error message for SAP code not found.
        
        Args:
            sap_code: SAP code that was not found
            
        Returns:
            Formatted error message
        """
        if not self.material_index:
            return f"SAP code {sap_code} not found (index not loaded)."

        # Suggest similar SAP codes
        available_codes = [m.sap_code for m in self.material_index.materials]
        
        message = (
            f"SAP code {sap_code} not found in material index.\n"
        )

        if available_codes:
            message += (
                f"Available SAP codes (first 5): "
                f"{', '.join(available_codes[:5])}\n"
            )

        return message
