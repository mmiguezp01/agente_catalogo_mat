"""Tests for NLU models and dataclasses."""

import pytest

from src.nlu.models import (
    Entity,
    EntityType,
    Intent,
    IntentType,
    NLUConfig,
    ParsedRequest,
)


class TestEntity:
    """Tests for Entity dataclass."""

    def test_sap_code_entity(self) -> None:
        """Test creating SAP code entity."""
        entity = Entity(
            entity_type=EntityType.SAP_CODE,
            value="1102214",
            confidence=1.0,
            matched_text="1102214",
        )

        assert entity.entity_type == EntityType.SAP_CODE
        assert entity.value == "1102214"
        assert entity.confidence == 1.0

    def test_material_name_entity(self) -> None:
        """Test creating material name entity."""
        entity = Entity(
            entity_type=EntityType.MATERIAL_NAME,
            value="Válvula seg.sup.",
            confidence=0.85,
            matched_text="válvula",
        )

        assert entity.entity_type == EntityType.MATERIAL_NAME
        assert entity.value == "Válvula seg.sup."
        assert entity.confidence == 0.85

    def test_entity_invalid_confidence(self) -> None:
        """Test entity with invalid confidence."""
        with pytest.raises(ValueError):
            Entity(
                entity_type=EntityType.SAP_CODE,
                value="1102214",
                confidence=1.5,  # Invalid: > 1.0
                matched_text="1102214",
            )

    def test_entity_with_positions(self) -> None:
        """Test entity with start/end positions."""
        entity = Entity(
            entity_type=EntityType.SAP_CODE,
            value="1102214",
            confidence=1.0,
            matched_text="1102214",
            start_pos=5,
            end_pos=12,
        )

        assert entity.start_pos == 5
        assert entity.end_pos == 12


class TestIntent:
    """Tests for Intent dataclass."""

    def test_intent_creation(self) -> None:
        """Test creating intent."""
        intent = Intent(
            intent_type=IntentType.GET_SPECIFICATIONS_BY_SAP,
            confidence=0.95,
            matched_keywords=["especificaciones", "especificación"],
            primary_keyword="especificaciones",
        )

        assert intent.intent_type == IntentType.GET_SPECIFICATIONS_BY_SAP
        assert intent.confidence == 0.95
        assert len(intent.matched_keywords) == 2

    def test_intent_invalid_confidence(self) -> None:
        """Test intent with invalid confidence."""
        with pytest.raises(ValueError):
            Intent(
                intent_type=IntentType.GET_SPECIFICATIONS_BY_SAP,
                confidence=-0.1,  # Invalid: < 0.0
            )

    def test_unknown_intent(self) -> None:
        """Test unknown intent."""
        intent = Intent(
            intent_type=IntentType.UNKNOWN,
            confidence=0.0,
        )

        assert intent.intent_type == IntentType.UNKNOWN


class TestParsedRequest:
    """Tests for ParsedRequest dataclass."""

    def test_parsed_request_creation(self) -> None:
        """Test creating ParsedRequest."""
        intent = Intent(
            intent_type=IntentType.GET_SPECIFICATIONS_BY_SAP,
            confidence=0.95,
        )
        entity = Entity(
            entity_type=EntityType.SAP_CODE,
            value="1102214",
            confidence=1.0,
            matched_text="1102214",
        )

        parsed = ParsedRequest(
            original_input="Get specs for 1102214",
            intent=intent,
            entities=[entity],
            language="en",
            overall_confidence=0.95,
        )

        assert parsed.original_input == "Get specs for 1102214"
        assert parsed.intent.intent_type == IntentType.GET_SPECIFICATIONS_BY_SAP
        assert len(parsed.entities) == 1
        assert parsed.language == "en"

    def test_get_entity_by_type(self) -> None:
        """Test retrieving entity by type."""
        sap_entity = Entity(
            entity_type=EntityType.SAP_CODE,
            value="1102214",
            confidence=1.0,
            matched_text="1102214",
        )
        name_entity = Entity(
            entity_type=EntityType.MATERIAL_NAME,
            value="Válvula",
            confidence=0.8,
            matched_text="válvula",
        )

        intent = Intent(
            intent_type=IntentType.GET_SPECIFICATIONS_BY_SAP,
            confidence=0.95,
        )

        parsed = ParsedRequest(
            original_input="test",
            intent=intent,
            entities=[sap_entity, name_entity],
        )

        retrieved_sap = parsed.get_entity_by_type(EntityType.SAP_CODE)
        assert retrieved_sap is not None
        assert retrieved_sap.value == "1102214"

        retrieved_name = parsed.get_entity_by_type(EntityType.MATERIAL_NAME)
        assert retrieved_name is not None
        assert retrieved_name.value == "Válvula"

    def test_convenience_methods(self) -> None:
        """Test SAP code and material name convenience methods."""
        sap_entity = Entity(
            entity_type=EntityType.SAP_CODE,
            value="1102214",
            confidence=1.0,
            matched_text="1102214",
        )

        intent = Intent(
            intent_type=IntentType.GET_SPECIFICATIONS_BY_SAP,
            confidence=0.95,
        )

        parsed = ParsedRequest(
            original_input="test",
            intent=intent,
            entities=[sap_entity],
        )

        assert parsed.get_sap_code() == "1102214"
        assert parsed.get_material_name() is None


class TestNLUConfig:
    """Tests for NLUConfig dataclass."""

    def test_default_config(self) -> None:
        """Test default configuration."""
        config = NLUConfig()

        assert config.min_intent_confidence == 0.6
        assert config.min_entity_confidence == 0.7
        assert config.fuzzy_match_threshold == 0.8
        assert config.detect_language is True
        assert config.default_language == "en"

    def test_custom_config(self) -> None:
        """Test custom configuration."""
        config = NLUConfig(
            min_intent_confidence=0.8,
            min_entity_confidence=0.85,
            fuzzy_match_threshold=0.9,
        )

        assert config.min_intent_confidence == 0.8
        assert config.min_entity_confidence == 0.85
        assert config.fuzzy_match_threshold == 0.9

    def test_invalid_confidence_threshold(self) -> None:
        """Test invalid confidence thresholds."""
        with pytest.raises(ValueError):
            NLUConfig(min_intent_confidence=1.5)

        with pytest.raises(ValueError):
            NLUConfig(fuzzy_match_threshold=-0.1)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
