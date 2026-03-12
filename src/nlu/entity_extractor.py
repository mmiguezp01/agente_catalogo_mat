"""Entity extraction from user input (SAP codes and material names)."""

import logging
import re
from typing import List, Optional

from .models import Entity, EntityType

logger = logging.getLogger(__name__)


class EntityExtractor:
    """Extracts entities (SAP codes and material names) from user input.
    
    SAP codes: 7-digit numbers (e.g., 1102214)
    Material names: Text that matches material names in the catalog
    """

    # Regex pattern for SAP codes: exactly 7 digits
    SAP_CODE_PATTERN = re.compile(r"\b\d{7}\b")

    def __init__(self):
        """Initialize entity extractor."""
        pass

    def extract(self, text: str) -> List[Entity]:
        """Extract all entities from input text.
        
        Args:
            text: Input text to extract entities from
            
        Returns:
            List of extracted Entity objects
        """
        logger.debug(f"Extracting entities from: '{text}'")

        entities = []

        # Extract SAP codes
        sap_entities = self._extract_sap_codes(text)
        entities.extend(sap_entities)

        # Extract material names (residual text after SAP codes)
        name_entities = self._extract_material_names(text, sap_entities)
        entities.extend(name_entities)

        logger.debug(f"Extracted {len(entities)} entities: {entities}")
        return entities

    def _extract_sap_codes(self, text: str) -> List[Entity]:
        """Extract SAP codes from text using regex pattern.
        
        SAP codes are 7-digit numbers. Confidence is 1.0 (exact match).
        Also handles sequences of 8+ digits by extracting valid 7-digit
        substrings using a sliding window approach.
        
        Args:
            text: Text to extract SAP codes from
            
        Returns:
            List of SAP code entities
        """
        sap_entities = []
        seen_codes = set()  # Track extracted codes to avoid duplicates

        # First, extract codes with word boundaries (standard case)
        for match in self.SAP_CODE_PATTERN.finditer(text):
            sap_code = match.group(0)
            if sap_code not in seen_codes:
                start_pos = match.start()
                end_pos = match.end()

                entity = Entity(
                    entity_type=EntityType.SAP_CODE,
                    value=sap_code,
                    confidence=1.0,  # Exact regex match = high confidence
                    matched_text=sap_code,
                    start_pos=start_pos,
                    end_pos=end_pos,
                )
                sap_entities.append(entity)
                seen_codes.add(sap_code)
                logger.debug(f"Extracted SAP code: {sap_code}")

        # Second, find sequences of 8+ consecutive digits and extract
        # 7-digit substrings using sliding window
        digit_pattern = re.compile(r"\d{8,}")
        for match in digit_pattern.finditer(text):
            digit_sequence = match.group(0)
            start_pos = match.start()

            # Use sliding window to extract all 7-digit substrings
            for i in range(len(digit_sequence) - 6):
                candidate_code = digit_sequence[i : i + 7]
                if candidate_code not in seen_codes:
                    entity = Entity(
                        entity_type=EntityType.SAP_CODE,
                        value=candidate_code,
                        confidence=0.9,  # Slightly lower confidence
                        matched_text=candidate_code,
                        start_pos=start_pos + i,
                        end_pos=start_pos + i + 7,
                    )
                    sap_entities.append(entity)
                    seen_codes.add(candidate_code)
                    logger.debug(
                        f"Extracted SAP code from digit sequence: "
                        f"{candidate_code}"
                    )

        return sap_entities

    def _extract_material_names(
        self, text: str, sap_entities: List[Entity]
    ) -> List[Entity]:
        """Extract material names from text.
        
        Material names are extracted as residual text after removing SAP codes
        and common punctuation. Confidence starts at 0.0 (will be validated later).
        
        Args:
            text: Original text
            sap_entities: Already extracted SAP entities
            
        Returns:
            List of material name entities
        """
        name_entities = []

        # Remove SAP codes from text to get residual material name
        remaining_text = text
        for sap_entity in sap_entities:
            remaining_text = remaining_text.replace(
                sap_entity.matched_text, ""
            )

        # Clean up the remaining text
        remaining_text = remaining_text.strip()

        # Remove common query words and punctuation
        query_stopwords = [
            # Spanish prepositions
            "del",
            "de",
            "para",
            "con",
            "sin",
            # English prepositions and articles
            "the",
            "for",
            "a",
            "an",
            "is",
            "by",
            "of",
            # Query verbs/action words
            "get",
            "give",
            "show",
            "tell",
            "find",
            "specs",
            "specifications",
            "info",
            "information",
            "details",
            "data",
            "list",
            "search",
            "look",
            "have",
            "need",
            "want",
            "require",
            "dar",
            "mostrar",
            "dime",
            "dame",
            "buscar",
            "encuentr",
            "encuentra",
            "tengo",
            "necesito",
            "quiero",
        ]

        tokens = remaining_text.split()
        material_tokens = []

        for token in tokens:
            # Remove punctuation
            token_clean = token.strip(".,!?;:-")

            # Skip stopwords
            if token_clean.lower() in query_stopwords:
                continue

            # Skip if empty
            if token_clean:
                material_tokens.append(token_clean)

        # Reconstruct material name
        if material_tokens:
            material_name = " ".join(material_tokens)

            # Skip very short names (likely noise)
            if len(material_name) > 2:
                entity = Entity(
                    entity_type=EntityType.MATERIAL_NAME,
                    value=material_name,
                    confidence=0.0,  # Will be validated against index
                    matched_text=material_name,
                )
                name_entities.append(entity)
                logger.debug(f"Extracted material name candidate: '{material_name}'")

        return name_entities

    def has_sap_code(self, text: str) -> bool:
        """Check if text contains a SAP code.
        
        Args:
            text: Text to check
            
        Returns:
            True if SAP code found
        """
        return bool(self.SAP_CODE_PATTERN.search(text))

    def has_material_name(
        self, text: str, min_length: int = 3
    ) -> bool:
        """Check if text appears to contain a material name.
        
        Args:
            text: Text to check
            min_length: Minimum length for name (default 3)
            
        Returns:
            True if potential material name found
        """
        # Remove SAP codes
        remaining = self.SAP_CODE_PATTERN.sub("", text).strip()
        # Check if meaningful text remains
        return len(remaining) >= min_length

    def extract_sap_code_value(self, text: str) -> Optional[str]:
        """Convenience method to extract a single SAP code from text.
        
        Args:
            text: Text to search
            
        Returns:
            First SAP code found or None
        """
        match = self.SAP_CODE_PATTERN.search(text)
        return match.group(0) if match else None

    def extract_all_sap_codes(self, text: str) -> List[str]:
        """Extract all SAP codes from text.
        
        Args:
            text: Text to search
            
        Returns:
            List of all SAP codes found
        """
        return self.SAP_CODE_PATTERN.findall(text)
