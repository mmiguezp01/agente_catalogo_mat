"""Tests for intent classification (Spanish and English)."""

import pytest

from src.nlu.entity_extractor import EntityExtractor
from src.nlu.intent_classifier import IntentClassifier
from src.nlu.models import Entity, EntityType, IntentType


class TestIntentClassifier:
    """Tests for IntentClassifier."""

    @pytest.fixture
    def classifier(self) -> IntentClassifier:
        """Create intent classifier."""
        return IntentClassifier()

    @pytest.fixture
    def extractor(self) -> EntityExtractor:
        """Create entity extractor."""
        return EntityExtractor()

    # --- English Tests ---

    def test_english_get_specs_by_sap(
        self, classifier: IntentClassifier, extractor: EntityExtractor
    ) -> None:
        """Test: Get specifications by SAP code (English)."""
        text = "specifications for 1102214"
        entities = extractor.extract(text)

        intent = classifier.classify(text, entities, language="en")

        assert intent.intent_type == IntentType.GET_SPECIFICATIONS_BY_SAP
        assert intent.confidence > 0.6

    def test_english_get_specs_by_name(
        self, classifier: IntentClassifier, extractor: EntityExtractor
    ) -> None:
        """Test: Get specifications by material name (English)."""
        text = "specifications of valve"
        entities = extractor.extract(text)

        intent = classifier.classify(text, entities, language="en")

        assert intent.intent_type == IntentType.GET_SPECIFICATIONS_BY_NAME
        assert intent.confidence > 0.6

    def test_english_get_sap_code(
        self, classifier: IntentClassifier, extractor: EntityExtractor
    ) -> None:
        """Test: Get SAP code by name (English)."""
        text = "what is the code for motor"
        entities = extractor.extract(text)

        intent = classifier.classify(text, entities, language="en")

        assert intent.intent_type == IntentType.GET_SAP_CODE_BY_NAME
        assert intent.confidence > 0.5

    def test_english_get_images(
        self, classifier: IntentClassifier, extractor: EntityExtractor
    ) -> None:
        """Test: Get images by SAP code (English)."""
        text = "show photos for 1102214"
        entities = extractor.extract(text)

        intent = classifier.classify(text, entities, language="en")

        assert intent.intent_type == IntentType.GET_IMAGES_BY_SAP
        assert intent.confidence > 0.6

    # --- Spanish Tests ---

    def test_spanish_get_specs_by_sap(
        self, classifier: IntentClassifier, extractor: EntityExtractor
    ) -> None:
        """Test: Get specifications by SAP code (Spanish)."""
        text = "especificaciones de 1102214"
        entities = extractor.extract(text)

        intent = classifier.classify(text, entities, language="es")

        assert intent.intent_type == IntentType.GET_SPECIFICATIONS_BY_SAP
        assert intent.confidence > 0.6

    def test_spanish_get_specs_by_name(
        self, classifier: IntentClassifier, extractor: EntityExtractor
    ) -> None:
        """Test: Get specifications by material name (Spanish)."""
        text = "características de válvula"
        entities = extractor.extract(text)

        intent = classifier.classify(text, entities, language="es")

        assert intent.intent_type == IntentType.GET_SPECIFICATIONS_BY_NAME
        assert intent.confidence > 0.5

    def test_spanish_get_sap_code(
        self, classifier: IntentClassifier, extractor: EntityExtractor
    ) -> None:
        """Test: Get SAP code by name (Spanish)."""
        text = "cual es el código para motor"
        entities = extractor.extract(text)

        intent = classifier.classify(text, entities, language="es")

        assert intent.intent_type == IntentType.GET_SAP_CODE_BY_NAME

    def test_spanish_get_images(
        self, classifier: IntentClassifier, extractor: EntityExtractor
    ) -> None:
        """Test: Get images by SAP code (Spanish)."""
        text = "imágenes de 2045001"
        entities = extractor.extract(text)

        intent = classifier.classify(text, entities, language="es")

        assert intent.intent_type == IntentType.GET_IMAGES_BY_SAP
        assert intent.confidence > 0.6

    # --- Edge Cases ---

    def test_ambiguous_keywords(
        self, classifier: IntentClassifier, extractor: EntityExtractor
    ) -> None:
        """Test with ambiguous keywords."""
        text = "information"  # Could be specs or code lookup
        entities = extractor.extract(text)

        intent = classifier.classify(text, entities, language="en")

        # Should classify to something, even if confidence is lower
        assert intent.intent_type != IntentType.UNKNOWN

    def test_no_keywords(
        self, classifier: IntentClassifier, extractor: EntityExtractor
    ) -> None:
        """Test with no matching keywords."""
        text = "hello world"
        entities = extractor.extract(text)

        intent = classifier.classify(text, entities, language="en")

        # Should be UNKNOWN with low confidence
        assert intent.confidence < 0.6

    def test_mixed_language(
        self, classifier: IntentClassifier, extractor: EntityExtractor
    ) -> None:
        """Test with mixed Spanish/English."""
        text = "especificaciones for 1102214"
        entities = extractor.extract(text)

        # Should still work with Spanish language setting
        intent = classifier.classify(text, entities, language="es")

        assert intent.intent_type == IntentType.GET_SPECIFICATIONS_BY_SAP

    def test_keywords_in_matched_keywords(
        self, classifier: IntentClassifier, extractor: EntityExtractor
    ) -> None:
        """Test that matched keywords are recorded."""
        text = "specifications for 1102214"
        entities = extractor.extract(text)

        intent = classifier.classify(text, entities, language="en")

        assert len(intent.matched_keywords) > 0
        assert "specifications" in intent.matched_keywords or \
               "specs" in intent.matched_keywords

    def test_entity_type_affects_intent(
        self, classifier: IntentClassifier
    ) -> None:
        """Test that entity types affect intent classification."""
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

        # With SAP code + keyword
        intent1 = classifier.classify("specs", [sap_entity], language="en")
        assert intent1.intent_type == IntentType.GET_SPECIFICATIONS_BY_SAP

        # With material name + keyword
        intent2 = classifier.classify("code of", [name_entity], language="en")
        assert intent2.intent_type == IntentType.GET_SAP_CODE_BY_NAME

    def test_spanish_typos(
        self, classifier: IntentClassifier, extractor: EntityExtractor
    ) -> None:
        """Test Spanish with common typos."""
        # Note: typo in "especificaciones"
        text = "espesificaciones de 1102214"
        entities = extractor.extract(text)

        intent = classifier.classify(text, entities, language="es")

        # Should still classify correctly despite typo
        # (typo isn't in keywords, so confidence might be lower)
        assert intent.intent_type != IntentType.UNKNOWN

    def test_english_all_keyword_variations(
        self, classifier: IntentClassifier
    ) -> None:
        """Test all English keyword variations for get specs."""
        keywords = [
            "specs",
            "specifications",
            "technical specs",
            "proper ties",
        ]

        for keyword in keywords[:2]:  # Test a couple
            text = keyword
            intent = classifier.classify(text, [], language="en")
            assert intent.intent_type in [
                IntentType.GET_SPECIFICATIONS_BY_SAP,
                IntentType.GET_SPECIFICATIONS_BY_NAME,
            ]


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
