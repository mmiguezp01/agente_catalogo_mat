"""Tests for entity extraction."""

import pytest

from src.nlu.entity_extractor import EntityExtractor
from src.nlu.models import EntityType


class TestEntityExtractor:
    """Tests for EntityExtractor class."""

    @pytest.fixture
    def extractor(self) -> EntityExtractor:
        """Create entity extractor instance."""
        return EntityExtractor()

    def test_extract_single_sap_code(self, extractor: EntityExtractor) -> None:
        """Test extracting single SAP code."""
        text = "Give me specs for 1102214"
        entities = extractor.extract(text)

        sap_entities = [
            e for e in entities if e.entity_type == EntityType.SAP_CODE
        ]
        assert len(sap_entities) == 1
        assert sap_entities[0].value == "1102214"
        assert sap_entities[0].confidence == 1.0

    def test_extract_multiple_sap_codes(self, extractor: EntityExtractor) -> None:
        """Test extracting multiple SAP codes."""
        text = "Compare 1102214 and 2045001"
        entities = extractor.extract(text)

        sap_entities = [
            e for e in entities if e.entity_type == EntityType.SAP_CODE
        ]
        assert len(sap_entities) == 2
        assert sap_entities[0].value == "1102214"
        assert sap_entities[1].value == "2045001"

    def test_extract_material_name(self, extractor: EntityExtractor) -> None:
        """Test extracting material name."""
        text = "Get specs for Válvula seg.sup."
        entities = extractor.extract(text)

        name_entities = [
            e for e in entities if e.entity_type == EntityType.MATERIAL_NAME
        ]
        assert len(name_entities) == 1
        assert "válvula" in name_entities[0].value.lower()

    def test_sap_code_only(self, extractor: EntityExtractor) -> None:
        """Test with SAP code only."""
        text = "1102214"
        entities = extractor.extract(text)

        assert len(entities) == 1
        assert entities[0].entity_type == EntityType.SAP_CODE
        assert entities[0].value == "1102214"

    def test_material_name_only(self, extractor: EntityExtractor) -> None:
        """Test with material name only."""
        text = "Válvula seguridad superior"
        entities = extractor.extract(text)

        name_entities = [
            e for e in entities if e.entity_type == EntityType.MATERIAL_NAME
        ]
        assert len(name_entities) == 1

    def test_sap_code_with_name(self, extractor: EntityExtractor) -> None:
        """Test extracting both SAP code and name."""
        text = "Get info on 1102214 Válvula de seguridad"
        entities = extractor.extract(text)

        sap_entities = [
            e for e in entities if e.entity_type == EntityType.SAP_CODE
        ]
        name_entities = [
            e for e in entities if e.entity_type == EntityType.MATERIAL_NAME
        ]

        assert len(sap_entities) == 1
        assert len(name_entities) == 1

    def test_invalid_sap_code_too_short(
        self, extractor: EntityExtractor
    ) -> None:
        """Test that 6-digit number is not recognized as SAP."""
        text = "Code 110221 is not valid"
        entities = extractor.extract(text)

        sap_entities = [
            e for e in entities if e.entity_type == EntityType.SAP_CODE
        ]
        assert len(sap_entities) == 0

    def test_invalid_sap_code_too_long(
        self, extractor: EntityExtractor
    ) -> None:
        """Test that 8-digit number is not recognized as single SAP."""
        text = "Code 11022145 is too long"
        entities = extractor.extract(text)

        sap_entities = [
            e for e in entities if e.entity_type == EntityType.SAP_CODE
        ]
        # Should extract 1102214 but not 11022145
        assert any(e.value == "1102214" for e in sap_entities)

    def test_has_sap_code(self, extractor: EntityExtractor) -> None:
        """Test checking for SAP code presence."""
        assert extractor.has_sap_code("Give me 1102214") is True
        assert extractor.has_sap_code("Give me specs") is False

    def test_has_material_name(self, extractor: EntityExtractor) -> None:
        """Test checking for material name."""
        assert extractor.has_material_name("Válvula de seguridad") is True
        assert extractor.has_material_name("1102214") is False

    def test_extract_sap_code_value(self, extractor: EntityExtractor) -> None:
        """Test convenience method to extract single SAP code."""
        assert extractor.extract_sap_code_value("Code is 1102214") == "1102214"
        assert extractor.extract_sap_code_value("No code here") is None

    def test_extract_all_sap_codes(self, extractor: EntityExtractor) -> None:
        """Test extracting all SAP codes."""
        codes = extractor.extract_all_sap_codes("1102214 or 2045001 or 3001500")
        assert len(codes) == 3
        assert "1102214" in codes
        assert "2045001" in codes
        assert "3001500" in codes

    def test_spanish_material_names(self, extractor: EntityExtractor) -> None:
        """Test extracting Spanish material names."""
        text = "Características de Válvula seg.sup. párbol"
        entities = extractor.extract(text)

        name_entities = [
            e for e in entities if e.entity_type == EntityType.MATERIAL_NAME
        ]
        assert len(name_entities) >= 1

    def test_sap_code_with_special_chars(
        self, extractor: EntityExtractor
    ) -> None:
        """Test SAP code with surrounding special characters."""
        text = "Code: 1102214! Check it."
        entities = extractor.extract(text)

        sap_entities = [
            e for e in entities if e.entity_type == EntityType.SAP_CODE
        ]
        assert len(sap_entities) == 1
        assert sap_entities[0].value == "1102214"

    def test_empty_text(self, extractor: EntityExtractor) -> None:
        """Test with empty text."""
        entities = extractor.extract("")
        assert len(entities) == 0

    def test_only_numbers(self, extractor: EntityExtractor) -> None:
        """Test with only numbers."""
        text = "123 456 789"
        entities = extractor.extract(text)
        # Should find no valid 7-digit SAP codes in this
        sap_entities = [
            e for e in entities if e.entity_type == EntityType.SAP_CODE
        ]
        assert len(sap_entities) == 0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
