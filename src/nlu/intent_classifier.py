"""Intent classification based on keywords and entity types."""

import logging
from typing import Optional

from .keywords import KeywordTemplate
from .models import Entity, EntityType, Intent, IntentType

logger = logging.getLogger(__name__)


class IntentClassifier:
    """Classifies user input into one of the 4 supported intents.
    
    Uses rule-based keyword matching with confidence scoring.
    Intent classification depends on:
    1. Keywords present in input
    2. Entities detected (SAP code, material name)
    3. Keyword priority/specificity
    """

    def __init__(self):
        """Initialize intent classifier."""
        self.keyword_template = KeywordTemplate()

    def classify(
        self,
        text: str,
        detected_entities: list[Entity],
        language: str = "en",
    ) -> Intent:
        """Classify user input into an intent.
        
        Args:
            text: Normalized user input text
            detected_entities: List of entities extracted from text
            language: Language code ('es' or 'en')
            
        Returns:
            Intent object with type and confidence
        """
        logger.debug(
            f"Classifying intent for: '{text}' (lang={language})"
        )

        # Get keywords for language
        keywords_dict = KeywordTemplate.get_keywords_by_language(language)

        # Extract entity types for routing
        has_sap = any(
            e.entity_type == EntityType.SAP_CODE for e in detected_entities
        )
        has_name = any(
            e.entity_type == EntityType.MATERIAL_NAME for e in detected_entities
        )

        logger.debug(f"Entity detection: SAP={has_sap}, NAME={has_name}")

        # Score each intent
        intent_scores = {}

        for intent_key, intent_config in keywords_dict.items():
            score = self._score_intent(
                text=text,
                intent_key=intent_key,
                intent_config=intent_config,
                has_sap=has_sap,
                has_name=has_name,
            )
            intent_scores[intent_key] = score

        # Find best match
        best_intent = max(intent_scores.items(), key=lambda x: x[1]["score"])
        intent_key, score_info = best_intent

        # Convert intent key to IntentType
        intent_type_map = {
            "get_specifications_by_sap": IntentType.GET_SPECIFICATIONS_BY_SAP,
            "get_specifications_by_name": IntentType.GET_SPECIFICATIONS_BY_NAME,
            "get_sap_code_by_name": IntentType.GET_SAP_CODE_BY_NAME,
            "get_images_by_sap": IntentType.GET_IMAGES_BY_SAP,
        }

        intent_type = intent_type_map.get(intent_key, IntentType.UNKNOWN)

        logger.info(
            f"Classified intent: {intent_type.value} "
            f"(confidence={score_info['score']:.2f}, "
            f"keywords={score_info['matched_keywords']})"
        )

        return Intent(
            intent_type=intent_type,
            confidence=score_info["score"],
            matched_keywords=score_info["matched_keywords"],
            primary_keyword=score_info.get("primary_keyword"),
        )

    def _score_intent(
        self,
        text: str,
        intent_key: str,
        intent_config: dict,
        has_sap: bool,
        has_name: bool,
    ) -> dict:
        """Score an intent based on keyword and entity matches.
        
        Args:
            text: Normalized input text
            intent_key: Key of intent to score
            intent_config: Configuration for this intent
            has_sap: Whether SAP code was detected
            has_name: Whether material name was detected
            
        Returns:
            Dictionary with 'score' (0.0-1.0) and matched keywords
        """
        score = 0.0
        matched_keywords = []
        primary_keyword = None

        # 1. Check keyword presence (base score)
        keywords = intent_config["keywords"]
        for keyword in keywords:
            if keyword in text:
                matched_keywords.append(keyword)
                if not primary_keyword:
                    primary_keyword = keyword
                score += 0.3  # Each keyword match adds 0.3

        # 2. Check entity requirements (bonus/penalty)
        requires_sap = intent_config.get("requires_sap", False)
        requires_name = intent_config.get("requires_name", False)

        entity_match = True
        if requires_sap and not has_sap:
            entity_match = False
        if requires_name and not has_name:
            entity_match = False

        if entity_match and (requires_sap or requires_name):
            # Strong bonus for matching entity requirements
            score += 0.4
        elif not entity_match:
            # Penalty if requirements not met
            score = max(0, score - 0.4)

        # 3. Cap at 1.0
        score = min(1.0, score)

        return {
            "score": score,
            "matched_keywords": matched_keywords,
            "primary_keyword": primary_keyword,
        }

    def is_confident(
        self, intent: Intent, min_confidence: float = 0.6
    ) -> bool:
        """Check if intent classification is confident enough.
        
        Args:
            intent: Intent to evaluate
            min_confidence: Minimum confidence threshold (default 0.6)
            
        Returns:
            True if intent confidence meets threshold
        """
        return (
            intent.intent_type != IntentType.UNKNOWN
            and intent.confidence >= min_confidence
        )
