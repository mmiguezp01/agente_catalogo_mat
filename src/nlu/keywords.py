"""Keyword templates for intent classification in multiple languages."""

from typing import Dict, List


class KeywordTemplate:
    """Template for keyword-based intent detection.
    
    Manages multilingual keywords and their confidence weights.
    """

    # Spanish keywords for intent classification
    SPANISH_KEYWORDS = {
        # Flow 1: Get specifications by SAP code
        "get_specifications_by_sap": {
            "keywords": [
                "especificaciones",
                "especificación",
                "características",
                "característica",
                "datos técnicos",
                "obtén información",
                "detalles",
                "propiedades",
                "propiedad",
            ],
            "requires_sap": True,
            "requires_name": False,
            "priority": 1,  # Match specificity priority
        },
        # Flow 2: Get specifications by material name
        "get_specifications_by_name": {
            "keywords": [
                "especificaciones de",
                "specs de",
                "características de",
                "información de",
                "datos de",
                "detalles de",
            ],
            "requires_sap": False,
            "requires_name": True,
            "priority": 1,
        },
        # Flow 3: Get SAP code by material name
        "get_sap_code_by_name": {
            "keywords": [
                "pasar código",
                "cual codigo",
                "código sap",
                "código para",
                "sap código",
                "identificador",
                "código interno",
                "cual es el código",
                "cual es el sap",
                "código del",
            ],
            "requires_sap": False,
            "requires_name": True,
            "priority": 3,  # Higher priority to distinguish from specs
        },
        # Flow 4: Get images by SAP code
        "get_images_by_sap": {
            "keywords": [
                "imágenes",
                "imagen",
                "fotos",
                "foto",
                "fotografías",
                "fotografía",
                "visual",
                "visuales",
                "imagen de",
                "fotos de",
            ],
            "requires_sap": True,
            "requires_name": False,
            "priority": 3,
        },
    }

    # English keywords for intent classification
    ENGLISH_KEYWORDS = {
        # Flow 1: Get specifications by SAP code
        "get_specifications_by_sap": {
            "keywords": [
                "specifications",
                "specification",
                "specs",
                "specs for",
                "specifications for",
                "technical specs",
                "technical data",
                "details",
                "properties",
                "property",
            ],
            "requires_sap": True,
            "requires_name": False,
            "priority": 1,
        },
        # Flow 2: Get specifications by material name
        "get_specifications_by_name": {
            "keywords": [
                "specifications of",
                "specs of",
                "specifications about",
                "specs about",
                "details about",
                "details of",
                "information about",
                "information on",
            ],
            "requires_sap": False,
            "requires_name": True,
            "priority": 1,
        },
        # Flow 3: Get SAP code by material name
        "get_sap_code_by_name": {
            "keywords": [
                "code for",
                "sap code",
                "sap code for",
                "identifier",
                "what is the code",
                "what is the code for",
                "find the code",
                "give me code",
                "code of",
                "lookup code",
            ],
            "requires_sap": False,
            "requires_name": True,
            "priority": 3,
        },
        # Flow 4: Get images by SAP code
        "get_images_by_sap": {
            "keywords": [
                "images",
                "image",
                "photos",
                "photo",
                "pictures",
                "picture",
                "visual",
                "visuals",
                "image of",
                "photos of",
                "show me",
            ],
            "requires_sap": True,
            "requires_name": False,
            "priority": 3,
        },
    }

    @staticmethod
    def get_keywords_by_language(language: str) -> Dict[str, Dict]:
        """Get keyword templates for specified language.
        
        Args:
            language: Language code ('es' for Spanish, 'en' for English)
            
        Returns:
            Dictionary of intent keywords for the language
        """
        if language == "es":
            return KeywordTemplate.SPANISH_KEYWORDS
        elif language == "en":
            return KeywordTemplate.ENGLISH_KEYWORDS
        else:
            # Fallback to English if language not recognized
            return KeywordTemplate.ENGLISH_KEYWORDS

    @staticmethod
    def get_all_keywords(language: str) -> List[str]:
        """Get flat list of all keywords for a language.
        
        Args:
            language: Language code ('es' or 'en')
            
        Returns:
            List of all keywords for the language
        """
        keywords_dict = KeywordTemplate.get_keywords_by_language(language)
        all_keywords = []
        for intent_keywords in keywords_dict.values():
            all_keywords.extend(intent_keywords["keywords"])
        return all_keywords

    @staticmethod
    def detect_language(text: str) -> str:
        """Simple language detection based on character patterns.
        
        Args:
            text: Text to detect language for
            
        Returns:
            Language code ('es' for Spanish, 'en' for English, default 'en')
        """
        text_lower = text.lower()

        # Spanish indicators
        spanish_indicators = [
            "ñ",  # Spanish-specific letter
            "especificaciones",
            "código",
            "imágenes",
            "características",
            "de ",
            "para ",
        ]

        # Count Spanish indicators
        spanish_score = 0
        for indicator in spanish_indicators:
            if indicator in text_lower:
                spanish_score += 1

        # If we found Spanish indicators, assume Spanish
        if spanish_score >= 1:
            return "es"

        return "en"

    @staticmethod
    def is_question_format(text: str) -> bool:
        """Check if input is in question format.
        
        Args:
            text: Text to check
            
        Returns:
            True if text appears to be a question
        """
        text = text.strip()
        # Spanish questions often start with lowercase after punctuation
        # English and Spanish both use '?' at the end
        return "?" in text or text.startswith(("¿", "¡", "que", "cual", "como", "where", "what", "how"))

    @staticmethod
    def normalize_text(text: str) -> str:
        """Normalize text for keyword matching.
        
        Args:
            text: Text to normalize
            
        Returns:
            Normalized text (lowercase, extra spaces removed)
        """
        # Convert to lowercase
        text = text.lower()
        # Remove extra whitespace
        text = " ".join(text.split())
        # Remove common punctuation (but keep important ones like ?)
        text = text.replace(".", " ").replace(",", " ").replace("!", " ")
        return text
