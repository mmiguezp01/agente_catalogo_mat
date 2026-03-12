"""Data models for natural language understanding (NLU)."""

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


class IntentType(Enum):
    """Enumeration of supported user intents."""

    GET_SPECIFICATIONS_BY_SAP = "get_specifications_by_sap"
    GET_SPECIFICATIONS_BY_NAME = "get_specifications_by_name"
    GET_SAP_CODE_BY_NAME = "get_sap_code_by_name"
    GET_IMAGES_BY_SAP = "get_images_by_sap"
    UNKNOWN = "unknown"

    def __str__(self) -> str:
        """Return string representation."""
        return self.value


class EntityType(Enum):
    """Enumeration of entity types that can be extracted."""

    SAP_CODE = "sap_code"
    MATERIAL_NAME = "material_name"
    UNKNOWN = "unknown"

    def __str__(self) -> str:
        """Return string representation."""
        return self.value


@dataclass
class Entity:
    """Represents an extracted entity from user input.
    
    Attributes:
        entity_type: Type of entity (SAP_CODE, MATERIAL_NAME)
        value: The extracted value
        confidence: Confidence score (0.0 to 1.0)
        matched_text: The original text that was matched
        start_pos: Start position in original text (optional)
        end_pos: End position in original text (optional)
    """

    entity_type: EntityType
    value: str
    confidence: float
    matched_text: str
    start_pos: Optional[int] = None
    end_pos: Optional[int] = None

    def __post_init__(self) -> None:
        """Validate confidence is in valid range."""
        if not 0.0 <= self.confidence <= 1.0:
            raise ValueError(
                f"Confidence must be between 0.0 and 1.0, got {self.confidence}"
            )

    def __repr__(self) -> str:
        """Return string representation."""
        return (
            f"Entity(type={self.entity_type.value}, "
            f"value={self.value}, confidence={self.confidence:.2f})"
        )


@dataclass
class Intent:
    """Represents a classified user intent.
    
    Attributes:
        intent_type: Type of intent (from IntentType enum)
        confidence: Confidence score (0.0 to 1.0)
        matched_keywords: List of keywords that triggered this intent
        primary_keyword: The most specific keyword matched
    """

    intent_type: IntentType
    confidence: float
    matched_keywords: list[str] = field(default_factory=list)
    primary_keyword: Optional[str] = None

    def __post_init__(self) -> None:
        """Validate confidence is in valid range."""
        if not 0.0 <= self.confidence <= 1.0:
            raise ValueError(
                f"Confidence must be between 0.0 and 1.0, got {self.confidence}"
            )

    def __repr__(self) -> str:
        """Return string representation."""
        return (
            f"Intent(type={self.intent_type.value}, "
            f"confidence={self.confidence:.2f}, "
            f"keywords={self.matched_keywords})"
        )


@dataclass
class ParsedRequest:
    """Complete parse result of user input.
    
    Attributes:
        original_input: The raw user input
        intent: Classified intent
        entities: Extracted entities
        language: Detected language ('es' for Spanish, 'en' for English)
        overall_confidence: Overall confidence of the parse
        is_ambiguous: True if multiple valid interpretations exist
        ambiguity_reason: Explanation if ambiguous (e.g., multiple name matches)
        error_message: Error message if parsing failed
    """

    original_input: str
    intent: Intent
    entities: list[Entity] = field(default_factory=list)
    language: str = "en"
    overall_confidence: float = 0.0
    is_ambiguous: bool = False
    ambiguity_reason: Optional[str] = None
    error_message: Optional[str] = None

    def __post_init__(self) -> None:
        """Validate and compute overall confidence."""
        if not 0.0 <= self.overall_confidence <= 1.0:
            raise ValueError(
                f"Overall confidence must be 0.0-1.0, "
                f"got {self.overall_confidence}"
            )

    def get_entity_by_type(
        self, entity_type: EntityType
    ) -> Optional[Entity]:
        """Get first entity of given type.
        
        Args:
            entity_type: Type of entity to retrieve
            
        Returns:
            First matching Entity or None
        """
        for entity in self.entities:
            if entity.entity_type == entity_type:
                return entity
        return None

    def get_sap_code(self) -> Optional[str]:
        """Convenience method to get extracted SAP code.
        
        Returns:
            SAP code value or None if not extracted
        """
        entity = self.get_entity_by_type(EntityType.SAP_CODE)
        return entity.value if entity else None

    def get_material_name(self) -> Optional[str]:
        """Convenience method to get extracted material name.
        
        Returns:
            Material name value or None if not extracted
        """
        entity = self.get_entity_by_type(EntityType.MATERIAL_NAME)
        return entity.value if entity else None

    def __repr__(self) -> str:
        """Return string representation."""
        return (
            f"ParsedRequest(intent={self.intent.intent_type.value}, "
            f"lang={self.language}, confidence={self.overall_confidence:.2f}, "
            f"entities={len(self.entities)}, ambiguous={self.is_ambiguous})"
        )


@dataclass
class NLUConfig:
    """Configuration for NLU processing.
    
    Attributes:
        min_intent_confidence: Minimum confidence to accept intent (default 0.6)
        min_entity_confidence: Minimum confidence to accept entity (default 0.7)
        fuzzy_match_threshold: Levenshtein distance threshold (0.0-1.0, default 0.8)
        detect_language: Auto-detect language (default True)
        default_language: Language to assume if detection disabled (default 'en')
    """

    min_intent_confidence: float = 0.6
    min_entity_confidence: float = 0.7
    fuzzy_match_threshold: float = 0.8
    detect_language: bool = True
    default_language: str = "en"

    def __post_init__(self) -> None:
        """Validate configuration values."""
        if not 0.0 <= self.min_intent_confidence <= 1.0:
            raise ValueError("min_intent_confidence must be 0.0-1.0")
        if not 0.0 <= self.min_entity_confidence <= 1.0:
            raise ValueError("min_entity_confidence must be 0.0-1.0")
        if not 0.0 <= self.fuzzy_match_threshold <= 1.0:
            raise ValueError("fuzzy_match_threshold must be 0.0-1.0")
