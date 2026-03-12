"""Request parser - orchestrates NLU pipeline (classification + extraction)."""

import logging
from typing import Optional

from ..fuzzy_matcher import FuzzyMaterialMatcher
from ..models.document import MaterialIndex
from .entity_extractor import EntityExtractor
from .intent_classifier import IntentClassifier
from .keywords import KeywordTemplate
from .models import Entity, EntityType, IntentType, NLUConfig, ParsedRequest

logger = logging.getLogger(__name__)


class RequestParser:
    """Main NLU parser orchestrating intent classification and entity extraction.
    
    Pipeline:
    1. Detect language
    2. Normalize text
    3. Classify intent
    4. Extract entities
    5. Validate entities against MaterialIndex
    6. Return ParsedRequest with results
    
    Args:
        material_index: MaterialIndex for validating entities
        config: NLUConfig for tuning behavior
    """

    def __init__(
        self,
        material_index: MaterialIndex,
        config: Optional[NLUConfig] = None,
    ):
        """Initialize request parser.
        
        Args:
            material_index: Loaded MaterialIndex for entity validation
            config: Optional NLUConfig (uses defaults if not provided)
        """
        self.material_index = material_index
        self.config = config or NLUConfig()
        self.intent_classifier = IntentClassifier()
        self.entity_extractor = EntityExtractor()
        
        # Initialize fuzzy matcher for material name matching
        self.fuzzy_matcher = FuzzyMaterialMatcher(
            material_index.materials
        )

        logger.info(
            f"Initialized RequestParser with {len(material_index)} materials"
        )

    def parse(self, user_input: str) -> ParsedRequest:
        """Parse user input into structured request.
        
        Args:
            user_input: Raw user input
            
        Returns:
            ParsedRequest with intent, entities, and metadata
        """
        logger.info(f"Parsing user input: '{user_input}'")

        try:
            # Step 1: Detect language
            language = (
                KeywordTemplate.detect_language(user_input)
                if self.config.detect_language
                else self.config.default_language
            )
            logger.debug(f"Detected language: {language}")

            # Step 2: Normalize text
            normalized_text = KeywordTemplate.normalize_text(user_input)
            logger.debug(f"Normalized: '{normalized_text}'")

            # Step 3: Extract entities
            entities = self.entity_extractor.extract(normalized_text)
            logger.debug(f"Extracted {len(entities)} entities")

            # Step 4: Classify intent
            intent = self.intent_classifier.classify(
                text=normalized_text,
                detected_entities=entities,
                language=language,
            )
            logger.debug(f"Classified intent: {intent}")

            # Step 5: Validate and enrich entities
            validated_entities = self._validate_entities(entities)
            logger.debug(
                f"Validated {len(validated_entities)} entities"
            )

            # Step 6: Check for ambiguity
            is_ambiguous, ambiguity_reason = self._check_ambiguity(
                intent, validated_entities
            )

            # Step 7: Compute overall confidence
            overall_confidence = self._compute_overall_confidence(
                intent, validated_entities
            )

            # Step 8: Build ParsedRequest
            parsed_request = ParsedRequest(
                original_input=user_input,
                intent=intent,
                entities=validated_entities,
                language=language,
                overall_confidence=overall_confidence,
                is_ambiguous=is_ambiguous,
                ambiguity_reason=ambiguity_reason,
            )

            logger.info(f"Parse result: {parsed_request}")
            return parsed_request

        except Exception as e:
            logger.error(f"Error parsing request: {e}")
            # Return error ParsedRequest
            return ParsedRequest(
                original_input=user_input,
                intent=self.intent_classifier.classify(
                    text=user_input, detected_entities=[]
                ),
                entities=[],
                error_message=str(e),
            )

    def _validate_entities(
        self, entities: list[Entity]
    ) -> list[Entity]:
        """Validate entities against MaterialIndex and update confidence.
        
        Args:
            entities: Extracted entities
            
        Returns:
            List of entities with updated confidence scores
        """
        validated = []

        for entity in entities:
            if entity.entity_type == EntityType.SAP_CODE:
                # Validate SAP code against index
                validated_entity = self._validate_sap_code(entity)
            elif entity.entity_type == EntityType.MATERIAL_NAME:
                # Validate material name against index
                validated_entity = self._validate_material_name(entity)
            else:
                validated_entity = entity

            validated.append(validated_entity)

        return validated

    def _validate_sap_code(self, entity: Entity) -> Entity:
        """Validate SAP code and update confidence.
        
        Args:
            entity: SAP code entity
            
        Returns:
            Entity with updated confidence
        """
        sap_code = entity.value

        # Check if SAP code exists in index
        material = self.material_index.get_by_sap(sap_code)

        if material:
            # SAP code found - high confidence
            entity.confidence = 0.95
            logger.debug(f"✓ SAP {sap_code} found in index")
        else:
            # SAP code not found - lower confidence
            entity.confidence = 0.5
            logger.warning(
                f"⚠ SAP {sap_code} not found in material index"
            )

        return entity

    def _validate_material_name(self, entity: Entity) -> Entity:
        """Validate material name using robust fuzzy matching.
        
        Args:
            entity: Material name entity
            
        Returns:
            Entity with updated confidence
        """
        name = entity.value

        # Try exact match first
        name_lower = name.lower()
        if name_lower in self.material_index.name_to_sap:
            entity.confidence = 0.95
            logger.debug(f"✓ Exact match for '{name}'")
            return entity

        # Use FuzzyMaterialMatcher for robust matching
        # This handles diacritics, abbreviations, token matching, etc.
        match_result = self.fuzzy_matcher.match(name)
        
        if match_result.best_match:
            # Update entity with matched material info
            entity.confidence = match_result.best_match.score
            
            # Log match details
            logger.debug(
                f"✓ Fuzzy match for '{name}': "
                f"'{match_result.best_match.material.name}' "
                f"(score={match_result.best_match.score:.2f}, "
                f"tokens={match_result.best_match.matched_tokens})"
            )
            
            # Ambiguity check for this entity
            if match_result.is_ambiguous:
                entity.matched_text = (
                    f"{entity.matched_text} (ambiguous: "
                    f"{match_result.ambiguity_count} matches)"
                )
        else:
            # No good match found
            entity.confidence = 0.0
            logger.warning(
                f"✗ No match for material '{name}' "
                f"(best ratio={best_ratio:.2f})"
            )

        return entity

    def _check_ambiguity(
        self, intent, entities: list[Entity]
    ) -> tuple[bool, Optional[str]]:
        """Check if parsed request is ambiguous.
        
        Ambiguity cases:
        - Material name matches multiple materials in index
        - Intent confidence too low
        
        Args:
            intent: Classified intent
            entities: Validated entities
            
        Returns:
            Tuple of (is_ambiguous, reason)
        """
        # Get material name entity if present
        name_entity = next(
            (e for e in entities if e.entity_type == EntityType.MATERIAL_NAME),
            None,
        )

        if not name_entity or not name_entity.value:
            return False, None

        name = name_entity.value
        name_lower = name.lower()

        # Check for multiple matches in index
        matches = self.material_index.search_by_name(name)

        if len(matches) > 1:
            match_names = [m.name for m in matches]
            reason = (
                f"Found {len(matches)} materials matching '{name}': "
                f"{', '.join(match_names)}"
            )
            logger.warning(f"Ambiguous query: {reason}")
            return True, reason

        return False, None

    def _compute_overall_confidence(
        self, intent, entities: list[Entity]
    ) -> float:
        """Compute overall confidence for the parse.
        
        Combines intent confidence and entity confidences.
        
        Args:
            intent: Classified intent
            entities: Validated entities
            
        Returns:
            Overall confidence score (0.0-1.0)
        """
        # Start with intent confidence
        confidence = intent.confidence * 0.6  # Intent is 60% of score

        # Average entity confidences (40% of score)
        if entities:
            entity_confidence = sum(e.confidence for e in entities) / len(
                entities
            )
            confidence += entity_confidence * 0.4
        else:
            # No entities reduces confidence
            confidence *= 0.7

        return min(1.0, confidence)

    def is_valid(self, parsed_request: ParsedRequest) -> bool:
        """Check if parsed request meets minimum confidence thresholds.
        
        Args:
            parsed_request: ParsedRequest to validate
            
        Returns:
            True if request is valid for routing
        """
        # Check intent confidence
        if (
            parsed_request.intent.confidence
            < self.config.min_intent_confidence
        ):
            logger.warning(
                f"Intent confidence too low: "
                f"{parsed_request.intent.confidence:.2f} "
                f"< {self.config.min_intent_confidence}"
            )
            return False

        # Check entity confidences
        for entity in parsed_request.entities:
            if (
                entity.confidence
                < self.config.min_entity_confidence
            ):
                logger.warning(
                    f"Entity '{entity.value}' confidence too low: "
                    f"{entity.confidence:.2f} "
                    f"< {self.config.min_entity_confidence}"
                )
                return False

        return True
