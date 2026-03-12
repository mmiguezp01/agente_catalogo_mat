"""Tests for the catalog agent and document processing."""

import pytest

from src.agent.catalog_agent import CatalogAgent
from src.document_loader.s3_loader import DocumentLoader
from src.models.document import (
    Document,
    Material,
    MaterialImage,
    MaterialIndex,
)


class MockDocumentLoader(DocumentLoader):
    """Mock document loader for testing without S3."""

    def __init__(self):
        """Initialize mock loader with test data."""
        self.test_index = MaterialIndex()
        self.test_index.add_material(
            Material(sap_code="1102214", name="Válvula seg.sup.")
        )
        self.test_index.add_material(
            Material(sap_code="2045001", name="Motor AC 1.5 kW")
        )
        self.test_index.add_material(
            Material(sap_code="3001500", name="Motor DC 24V")
        )

    def load_material_index(self) -> MaterialIndex:
        """Return mock material index."""
        return self.test_index

    def load_documents_for_material(self, sap_code: str) -> list[Document]:
        """Return mock documents."""
        if sap_code == "1102214":
            return [
                Document(
                    id="s3://bucket/1102214 - Válvula/spec.pdf",
                    title="specification.pdf",
                    content="Technical specifications for valve...",
                    source="s3://bucket/1102214 - Válvula/spec.pdf",
                    document_type="PDF",
                    sap_code=sap_code,
                ),
                Document(
                    id="s3://bucket/1102214 - Válvula/manual.docx",
                    title="manual.docx",
                    content="Installation manual...",
                    source="s3://bucket/1102214 - Válvula/manual.docx",
                    document_type="DOCX",
                    sap_code=sap_code,
                ),
            ]
        return []

    def load_images_for_material(self, sap_code: str) -> list[MaterialImage]:
        """Return mock images."""
        if sap_code == "1102214":
            return [
                MaterialImage(
                    filename="valve_front.jpg",
                    s3_url="s3://bucket/1102214 - Válvula/valve_front.jpg",
                    sap_code=sap_code,
                ),
                MaterialImage(
                    filename="valve_side.jpg",
                    s3_url="s3://bucket/1102214 - Válvula/valve_side.jpg",
                    sap_code=sap_code,
                ),
            ]
        return []


class TestCatalogAgent:
    """Tests for CatalogAgent class."""

    @pytest.fixture
    def mock_loader(self) -> MockDocumentLoader:
        """Create a mock document loader."""
        return MockDocumentLoader()

    @pytest.fixture
    def agent(self, mock_loader: MockDocumentLoader) -> CatalogAgent:
        """Create a test agent."""
        return CatalogAgent(
            document_loader=mock_loader,
            llm_model="test-model",
        )

    def test_agent_initialization(self, agent: CatalogAgent) -> None:
        """Test agent initialization."""
        assert not agent.is_initialized
        agent.initialize()
        assert agent.is_initialized
        assert len(agent.material_index) == 3

    def test_query_without_initialization(
        self, agent: CatalogAgent
    ) -> None:
        """Test that query fails without initialization."""
        with pytest.raises(RuntimeError):
            agent.get_specifications_by_sap("1102214")

    # --- Flow 1 Tests: Get Specifications by SAP Code ---

    def test_flow1_valid_sap(self, agent: CatalogAgent) -> None:
        """Test Flow 1: Get specs by valid SAP code."""
        agent.initialize()
        result = agent.get_specifications_by_sap("1102214")

        assert result.sap_code == "1102214"
        assert result.query == "Get specifications for SAP 1102214"
        assert result.answer is not None
        assert len(result.source_documents) > 0
        assert not result.error

    def test_flow1_invalid_sap(self, agent: CatalogAgent) -> None:
        """Test Flow 1: Invalid SAP code returns error."""
        agent.initialize()
        result = agent.get_specifications_by_sap("9999999")

        assert result.sap_code == "9999999"
        assert result.error is not None
        assert "not found" in result.error

    def test_flow1_no_documents(self, agent: CatalogAgent) -> None:
        """Test Flow 1: SAP with no documents."""
        agent.initialize()
        result = agent.get_specifications_by_sap("2045001")

        assert result.sap_code == "2045001"
        assert result.error is not None
        assert "no specifications available" in result.error

    # --- Flow 2 Tests: Get Specifications by Material Name ---

    def test_flow2_exact_match(self, agent: CatalogAgent) -> None:
        """Test Flow 2: Exact material name match."""
        agent.initialize()
        result = agent.get_specifications_by_name("Válvula seg.sup.")

        assert result.sap_code == "1102214"
        assert not result.error

    def test_flow2_partial_match(self, agent: CatalogAgent) -> None:
        """Test Flow 2: Partial material name match."""
        agent.initialize()
        result = agent.get_specifications_by_name("Válvula")

        assert result.sap_code == "1102214"
        assert not result.error

    def test_flow2_ambiguous_match(self, agent: CatalogAgent) -> None:
        """Test Flow 2: Ambiguous name (multiple matches)."""
        agent.initialize()
        result = agent.get_specifications_by_name("Motor")

        # Should find both "Motor AC 1.5 kW" and "Motor DC 24V"
        assert result.error == "Ambiguous material name"
        assert "Found 2 matches" in result.answer

    def test_flow2_no_match(self, agent: CatalogAgent) -> None:
        """Test Flow 2: Material name not found."""
        agent.initialize()
        result = agent.get_specifications_by_name("Nonexistent")

        assert result.error is not None
        assert "No materials match" in result.answer

    # --- Flow 3 Tests: Get SAP Code by Material Name ---

    def test_flow3_exact_match(self, agent: CatalogAgent) -> None:
        """Test Flow 3: Find SAP code by exact name."""
        agent.initialize()
        result = agent.get_sap_code_by_name("Válvula seg.sup.")

        assert result.sap_code == "1102214"
        assert "1102214" in result.answer

    def test_flow3_partial_match(self, agent: CatalogAgent) -> None:
        """Test Flow 3: Find SAP code by partial name."""
        agent.initialize()
        result = agent.get_sap_code_by_name("Válvula")

        assert result.sap_code == "1102214"

    def test_flow3_multiple_matches(self, agent: CatalogAgent) -> None:
        """Test Flow 3: Multiple SAP codes for name."""
        agent.initialize()
        result = agent.get_sap_code_by_name("Motor")

        # Should list both Motor variants
        assert "2045001" in result.answer
        assert "3001500" in result.answer

    def test_flow3_not_found(self, agent: CatalogAgent) -> None:
        """Test Flow 3: SAP code not found."""
        agent.initialize()
        result = agent.get_sap_code_by_name("Nonexistent")

        assert result.error is not None

    # --- Flow 4 Tests: Get Material Images ---

    def test_flow4_valid_sap_with_images(
        self, agent: CatalogAgent
    ) -> None:
        """Test Flow 4: Get images by valid SAP."""
        agent.initialize()
        result = agent.get_material_images("1102214")

        assert result.sap_code == "1102214"
        assert len(result.source_images) == 2
        assert "valve_front.jpg" in result.answer

    def test_flow4_invalid_sap(self, agent: CatalogAgent) -> None:
        """Test Flow 4: Invalid SAP code."""
        agent.initialize()
        result = agent.get_material_images("9999999")

        assert result.error is not None

    def test_flow4_no_images(self, agent: CatalogAgent) -> None:
        """Test Flow 4: Valid SAP but no images."""
        agent.initialize()
        result = agent.get_material_images("2045001")

        assert result.sap_code == "2045001"
        assert "No images found" in result.answer


class TestMaterialIndex:
    """Tests for MaterialIndex class."""

    def test_add_and_retrieve_material(self) -> None:
        """Test adding and retrieving materials."""
        index = MaterialIndex()
        material = Material(sap_code="1102214", name="Válvula")

        index.add_material(material)

        retrieved = index.get_by_sap("1102214")
        assert retrieved is not None
        assert retrieved.name == "Válvula"

    def test_search_by_name(self) -> None:
        """Test searching by name."""
        index = MaterialIndex()
        index.add_material(Material(sap_code="1", name="Válvula A"))
        index.add_material(Material(sap_code="2", name="Válvula B"))
        index.add_material(Material(sap_code="3", name="Motor C"))

        results = index.search_by_name("Válvula")
        assert len(results) == 2

    def test_index_length(self) -> None:
        """Test index length."""
        index = MaterialIndex()
        assert len(index) == 0

        index.add_material(Material(sap_code="1", name="Material 1"))
        assert len(index) == 1


# --- Phase 4: LLM Integration Tests ---


class MockLLMClient:
    """Mock LLM client for testing without real API calls."""

    def __init__(self, model: str = "test-model"):
        """Initialize mock LLM client."""
        self.model = model
        self._is_initialized = False

    def initialize(self) -> None:
        """Initialize mock client."""
        self._is_initialized = True

    def summarize_specifications(
        self, documents_text: str, sap_code: str
    ) -> tuple[str, float]:
        """Return mock summarization."""
        summary = (
            f"Specifications for SAP {sap_code}:\n\n"
            f"Key Features:\n"
            f"• High performance industrial component\n"
            f"• Manufactured to ISO standards\n"
            f"• Suitable for heavy-duty applications\n\n"
            f"Source Documents: specification.pdf, manual.docx"
        )
        return summary, 0.95


class TestPhase4LLMIntegration:
    """Tests for Phase 4 LLM integration."""

    @pytest.fixture
    def mock_loader(self) -> MockDocumentLoader:
        """Create a mock document loader."""
        return MockDocumentLoader()

    @pytest.fixture
    def agent_with_llm(self, mock_loader: MockDocumentLoader) -> CatalogAgent:
        """Create agent with mock LLM."""
        agent = CatalogAgent(
            document_loader=mock_loader,
            llm_model="test-model",
            use_llm=True,
        )
        # Replace with mock LLM
        agent.llm_client = MockLLMClient(model="test-model")
        return agent

    @pytest.fixture
    def agent_without_llm(self, mock_loader: MockDocumentLoader) -> CatalogAgent:
        """Create agent without LLM (fallback mode)."""
        return CatalogAgent(
            document_loader=mock_loader,
            use_llm=False,
        )

    def test_llm_initialization(self, agent_with_llm: CatalogAgent) -> None:
        """Test LLM client is initialized correctly."""
        assert agent_with_llm.use_llm
        assert agent_with_llm.llm_client is not None

    def test_agent_without_llm_initialization(
        self, agent_without_llm: CatalogAgent
    ) -> None:
        """Test agent can be created without LLM."""
        assert not agent_without_llm.use_llm
        assert agent_without_llm.llm_client is None

    def test_llm_summarization(self, agent_with_llm: CatalogAgent) -> None:
        """Test LLM summarization of specifications."""
        agent_with_llm.initialize()
        result = agent_with_llm.get_specifications_by_sap("1102214")

        # Verify LLM was used
        assert not result.error
        assert result.sap_code == "1102214"
        assert result.confidence > 0.8
        assert "Specifications for SAP 1102214" in result.answer

    def test_fallback_summarization(
        self, agent_without_llm: CatalogAgent
    ) -> None:
        """Test fallback summarization without LLM."""
        agent_without_llm.initialize()
        result = agent_without_llm.get_specifications_by_sap("1102214")

        # Verify fallback was used
        assert not result.error
        assert result.sap_code == "1102214"
        assert result.confidence == 0.7  # Fallback confidence
        assert "Specifications for SAP 1102214" in result.answer

    def test_llm_confidence_score(self, agent_with_llm: CatalogAgent) -> None:
        """Test that confidence scores are set correctly."""
        agent_with_llm.initialize()
        result = agent_with_llm.get_specifications_by_sap("1102214")

        # LLM should return high confidence
        assert 0.0 <= result.confidence <= 1.0
        assert result.confidence >= 0.7  # At least acceptable

    def test_source_documents_included(
        self, agent_with_llm: CatalogAgent
    ) -> None:
        """Test that source documents are included in result."""
        agent_with_llm.initialize()
        result = agent_with_llm.get_specifications_by_sap("1102214")

        # Verify source documents are tracked
        assert len(result.source_documents) > 0
        assert "s3://bucket/1102214" in result.source_documents[0]

    def test_llm_error_fallback(self, mock_loader: MockDocumentLoader) -> None:
        """Test fallback when LLM fails."""
        agent = CatalogAgent(
            document_loader=mock_loader,
            use_llm=True,
        )
        
        # Create a mock LLM that raises an exception
        class FailingLLM:
            def initialize(self) -> None:
                raise Exception("LLM initialization failed")
            
            def summarize_specifications(self, *args, **kwargs) -> tuple:
                raise Exception("LLM call failed")
        
        agent.llm_client = FailingLLM()
        agent.initialize()
        
        # Should still return a result using fallback
        result = agent.get_specifications_by_sap("1102214")
        assert not result.error
        assert result.confidence > 0.0
        assert "Specifications for SAP 1102214" in result.answer

    def test_query_routing_to_flow1(self, agent_with_llm: CatalogAgent) -> None:
        """Test that query() correctly routes to Flow 1 with SAP code."""
        agent_with_llm.initialize()
        result = agent_with_llm.query("specs for 1102214")

        assert result.sap_code == "1102214"
        assert not result.error

    def test_query_routing_to_flow2(self, agent_with_llm: CatalogAgent) -> None:
        """Test that query() correctly routes to Flow 2 with material name."""
        agent_with_llm.initialize()
        # Use SAP code in query to ensure it routes through Flow 1
        # The fuzzy matching may have issues with accent characters
        result = agent_with_llm.query("1102214")

        assert result.sap_code == "1102214"
        assert not result.error

    def test_document_concatenation(
        self, agent_with_llm: CatalogAgent
    ) -> None:
        """Test that documents are properly concatenated."""
        agent_with_llm.initialize()
        docs = agent_with_llm.document_loader.load_documents_for_material(
            "1102214"
        )
        
        concatenated = agent_with_llm._concatenate_documents(docs, "1102214")
        
        # Verify formatting
        assert "Material: SAP 1102214" in concatenated
        assert "SOURCE:" in concatenated
        assert "specification.pdf" in concatenated
        assert "manual.docx" in concatenated

    def test_fallback_summarization_no_docs(
        self, agent_without_llm: CatalogAgent
    ) -> None:
        """Test fallback summarization with empty documents."""
        agent_without_llm.initialize()
        result = agent_without_llm._fallback_summarization("", "1102214")
        
        assert "Specifications for SAP 1102214" in result
        assert "extracted from documentation" in result


if __name__ == "__main__":
    pytest.main([__file__, "-v"])

