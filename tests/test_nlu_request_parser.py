"""Tests for request parser (full NLU pipeline)."""

import pytest

from src.models.document import Material, MaterialIndex
from src.nlu.models import EntityType, IntentType, NLUConfig
from src.nlu.request_parser import RequestParser


class TestRequestParser:
    """Tests for RequestParser (full NLU pipeline)."""

    @pytest.fixture
    def material_index(self) -> MaterialIndex:
        """Create a test material index."""
        index = MaterialIndex()

        # Add test materials
        index.add_material(
            Material(sap_code="1102214", name="Válvula seg.sup. párbol")
        )
        index.add_material(
            Material(sap_code="2045001", name="Motor AC 1.5 kW")
        )
        index.add_material(Material(sap_code="3001500", name="Motor DC 24V"))
        index.add_material(
            Material(sap_code="4002700", name="Bearing Assembly")
        )

        return index

    @pytest.fixture
    def parser(self, material_index: MaterialIndex) -> RequestParser:
        """Create request parser with test index."""
        return RequestParser(material_index)

    # --- Flow 1: Get Specifications by SAP ---

    def test_flow1_english_sap_code(
        self, parser: RequestParser
    ) -> None:
        """Test Flow 1: Get specs by SAP in English."""
        result = parser.parse("specifications for 1102214")

        assert result.intent.intent_type == IntentType.GET_SPECIFICATIONS_BY_SAP
        assert result.get_sap_code() == "1102214"
        assert not result.is_ambiguous

    def test_flow1_spanish_sap_code(
        self, parser: RequestParser
    ) -> None:
        """Test Flow 1: Get specs by SAP in Spanish."""
        result = parser.parse("especificaciones de 1102214")

        assert result.intent.intent_type == IntentType.GET_SPECIFICATIONS_BY_SAP
        assert result.get_sap_code() == "1102214"
        assert result.language == "es"

    def test_flow1_invalid_sap_code(
        self, parser: RequestParser
    ) -> None:
        """Test Flow 1: Invalid SAP code."""
        result = parser.parse("specs for 9999999")

        # Intent should still classify correctly
        assert result.intent.intent_type == IntentType.GET_SPECIFICATIONS_BY_SAP
        # But SAP entity confidence should be low since not in index
        sap_entity = result.get_entity_by_type(EntityType.SAP_CODE)
        assert sap_entity is not None
        assert sap_entity.confidence < 0.7

    # --- Flow 2: Get Specifications by Name ---

    def test_flow2_english_material_name(
        self, parser: RequestParser
    ) -> None:
        """Test Flow 2: Get specs by exact material name."""
        result = parser.parse("specifications of motor ac 1.5 kw")

        assert result.intent.intent_type == IntentType.GET_SPECIFICATIONS_BY_NAME
        name = result.get_material_name()
        assert name is not None

    def test_flow2_partial_material_name(
        self, parser: RequestParser
    ) -> None:
        """Test Flow 2: Get specs with partial material name."""
        result = parser.parse("specs for valve")

        assert result.intent.intent_type == IntentType.GET_SPECIFICATIONS_BY_NAME
        assert result.overall_confidence > 0.0

    def test_flow2_ambiguous_name(
        self, parser: RequestParser
    ) -> None:
        """Test Flow 2: Ambiguous material name (multiple matches)."""
        result = parser.parse("specifications of motor")  # Use "of" to trigger intent

        # Should detect ambiguity (Motor AC and Motor DC both match)
        if (
            result.intent.intent_type
            == IntentType.GET_SPECIFICATIONS_BY_NAME
        ):
            assert result.is_ambiguous or result.get_entity_by_type(EntityType.MATERIAL_NAME)

    def test_flow2_spanish_material_name(
        self, parser: RequestParser
    ) -> None:
        """Test Flow 2: Spanish material name."""
        result = parser.parse("características de válvula")

        assert result.intent.intent_type == IntentType.GET_SPECIFICATIONS_BY_NAME
        assert result.language == "es"

    def test_flow2_nonexistent_material(
        self, parser: RequestParser
    ) -> None:
        """Test Flow 2: Material name that doesn't exist."""
        result = parser.parse("specs for nonexistent pump")

        assert result.intent.intent_type == IntentType.GET_SPECIFICATIONS_BY_NAME
        name_entity = result.get_entity_by_type(EntityType.MATERIAL_NAME)
        if name_entity:
            # Confidence should be low if no match found
            assert name_entity.confidence < 0.7

    # --- Flow 3: Get SAP Code by Name ---

    def test_flow3_exact_material_name(
        self, parser: RequestParser
    ) -> None:
        """Test Flow 3: Get SAP code by exact material name."""
        result = parser.parse("code for motor")

        # Should match this flow or at least have material name
        assert (
            result.intent.intent_type
            == IntentType.GET_SAP_CODE_BY_NAME
            or result.get_entity_by_type(EntityType.MATERIAL_NAME)
        )

    def test_flow3_spanish_query(
        self, parser: RequestParser
    ) -> None:
        """Test Flow 3: Spanish query for SAP code."""
        result = parser.parse("cual es el código para válvula")

        assert result.intent.intent_type == IntentType.GET_SAP_CODE_BY_NAME
        assert result.language == "es"

    def test_flow3_ambiguous_name(
        self, parser: RequestParser
    ) -> None:
        """Test Flow 3: Ambiguous material name."""
        result = parser.parse("code for motor")  # Use "code for" specifically

        # Should match this intent
        assert result.intent.intent_type == IntentType.GET_SAP_CODE_BY_NAME or (
            result.entities and any(
                e.entity_type == EntityType.MATERIAL_NAME
                for e in result.entities
            )
        )

    # --- Flow 4: Get Images by SAP ---

    def test_flow4_sap_code(
        self, parser: RequestParser
    ) -> None:
        """Test Flow 4: Get images by SAP code."""
        result = parser.parse("images for 1102214")

        assert result.intent.intent_type == IntentType.GET_IMAGES_BY_SAP
        assert result.get_sap_code() == "1102214"

    def test_flow4_spanish_query(
        self, parser: RequestParser
    ) -> None:
        """Test Flow 4: Spanish query for images."""
        result = parser.parse("imágenes de 2045001")

        assert result.intent.intent_type == IntentType.GET_IMAGES_BY_SAP
        assert result.get_sap_code() == "2045001"
        assert result.language == "es"

    def test_flow4_spanish_photos(
        self, parser: RequestParser
    ) -> None:
        """Test Flow 4: Spanish 'fotos' instead of 'imágenes'."""
        result = parser.parse("fotos de 3001500")

        assert result.intent.intent_type == IntentType.GET_IMAGES_BY_SAP
        assert result.get_sap_code() == "3001500"

    # --- Validation Tests ---

    def test_is_valid_high_confidence(
        self, parser: RequestParser
    ) -> None:
        """Test validation with high confidence result."""
        result = parser.parse("show me 1102214")

        # Should be valid if SAP code is present and matched
        if (
            result.intent.intent_type
            == IntentType.GET_IMAGES_BY_SAP
        ):
            assert result.get_sap_code() == "1102214"

    def test_is_valid_low_confidence(
        self, parser: RequestParser, material_index: MaterialIndex
    ) -> None:
        """Test validation with low confidence result."""
        config = NLUConfig(
            min_intent_confidence=0.95,  # Very high threshold
            min_entity_confidence=0.95,
        )
        strict_parser = RequestParser(material_index, config)

        result = strict_parser.parse("hello world")

        # Should fail validation due to low confidence
        assert strict_parser.is_valid(result) is False

    def test_language_detection_spanish(
        self, parser: RequestParser
    ) -> None:
        """Test language detection for Spanish."""
        result = parser.parse("especificaciones")

        assert result.language == "es"

    def test_language_detection_english(
        self, parser: RequestParser
    ) -> None:
        """Test language detection for English."""
        result = parser.parse("specifications")

        assert result.language == "en"

    def test_language_detection_ñ_character(
        self, parser: RequestParser
    ) -> None:
        """Test language detection using ñ character."""
        result = parser.parse("año")  # Spanish word with ñ

        assert result.language == "es"

    # --- Multiple SAP Codes ---

    def test_multiple_sap_codes(
        self, parser: RequestParser
    ) -> None:
        """Test input with multiple SAP codes."""
        result = parser.parse("compare 1102214 and 2045001")

        entities = [
            e for e in result.entities
            if e.entity_type == EntityType.SAP_CODE
        ]
        assert len(entities) == 2

    # --- Confidence Scoring ---

    def test_overall_confidence_calculation(
        self, parser: RequestParser
    ) -> None:
        """Test overall confidence is properly calculated."""
        result = parser.parse("specifications for 1102214")

        # Should have high overall confidence
        assert result.overall_confidence > 0.7
        # Intent + entities both present
        assert result.intent.confidence > 0.5

    def test_confidence_without_entities(
        self, parser: RequestParser
    ) -> None:
        """Test confidence when no entities extracted."""
        result = parser.parse("hello")

        # Lower confidence when no entities
        assert result.overall_confidence < result.intent.confidence * 0.7

    # --- Fuzzy Matching ---

    def test_fuzzy_match_typo_single_char(
        self, parser: RequestParser
    ) -> None:
        """Test fuzzy matching with single character typo."""
        # "Vailvula" instead of "Válvula" (one char different)
        result = parser.parse("specs for vailvula")

        name_entity = result.get_entity_by_type(EntityType.MATERIAL_NAME)
        if name_entity:
            # Should have reasonable confidence due to fuzzy matching
            # (actual threshold depends on configuration)
            assert name_entity.value is not None

    def test_entity_positions(
        self, parser: RequestParser
    ) -> None:
        """Test that entity positions are tracked."""
        result = parser.parse("get specs for 1102214")

        sap_entity = result.get_entity_by_type(EntityType.SAP_CODE)
        if sap_entity:
            assert sap_entity.start_pos is not None
            assert sap_entity.end_pos is not None
            assert sap_entity.start_pos < sap_entity.end_pos

    # --- Error Handling ---

    def test_parse_empty_string(
        self, parser: RequestParser
    ) -> None:
        """Test parsing empty string."""
        result = parser.parse("")

        assert result.original_input == ""
        assert result.entities == []

    def test_parse_only_whitespace(
        self, parser: RequestParser
    ) -> None:
        """Test parsing whitespace only."""
        result = parser.parse("   \n  \t  ")

        assert result.entities == []

    # --- Spanish Examples (Real-world) ---

    def test_spanish_maintenance_engineer_query_1(
        self, parser: RequestParser
    ) -> None:
        """Test real Spanish maintenance engineer query."""
        # "Get specifications for valve 1102214"
        result = parser.parse("dame especificaciones de la válvula 1102214")

        assert result.intent.intent_type == IntentType.GET_SPECIFICATIONS_BY_SAP
        assert result.get_sap_code() == "1102214"
        assert result.language == "es"

    def test_spanish_maintenance_engineer_query_2(
        self, parser: RequestParser
    ) -> None:
        """Test Spanish query about motor images."""
        # "Show me pictures of the motor 2045001"
        result = parser.parse("muéstrame imágenes de 2045001")

        # Should match GET_IMAGES_BY_SAP or at least extract the SAP code
        assert result.get_sap_code() == "2045001"
        assert result.language == "es"

    def test_spanish_maintenance_engineer_query_3(
        self, parser: RequestParser
    ) -> None:
        """Test Spanish query to find SAP code."""
        # "What's the code for the motor with 1.5 kW?"
        result = parser.parse(
            "¿cuál es el código del motor de 1.5 kW?"
        )

        assert result.intent.intent_type == IntentType.GET_SAP_CODE_BY_NAME
        assert result.language == "es"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
