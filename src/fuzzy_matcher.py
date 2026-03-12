"""Robust fuzzy matching for material names with Spanish language support."""

import difflib
import re
import unicodedata
from dataclasses import dataclass, field
from typing import Optional

from src.models.document import Material


@dataclass
class FuzzyMatchConfig:
    """Configuration for fuzzy matching behavior."""

    # Scoring thresholds
    token_ratio_threshold: float = 0.75  # Min ratio for token matching
    sequence_ratio_threshold: float = 0.65  # Min for full sequence matching
    ambiguity_threshold: float = 0.70  # Min score to flag as ambiguous (multiple matches above this)

    # Token matching
    min_match_tokens: int = 1  # Minimum tokens that must match
    token_weight: float = 0.6  # Weight for token-based score
    sequence_weight: float = 0.4  # Weight for sequence-based score

    # Results
    top_n: int = 5  # Return top N candidates

    # Normalization
    normalize_diacritics: bool = True
    abbreviation_expansion: bool = True


@dataclass
class FuzzyCandidate:
    """A fuzzy matching candidate with scoring details."""

    material: Material
    score: float  # Overall score [0.0-1.0]
    token_score: float  # Score from token matching
    sequence_score: float  # Score from sequence matching
    matched_tokens: list[str] = field(default_factory=list)
    missing_tokens: list[str] = field(default_factory=list)
    reason: str = ""  # Debug info

    def __lt__(self, other: "FuzzyCandidate") -> bool:
        """Support sorting by score (descending)."""
        return self.score > other.score


@dataclass
class FuzzyMatchResult:
    """Result of fuzzy matching operation."""

    best_match: Optional[FuzzyCandidate] = None
    all_candidates: list[FuzzyCandidate] = field(default_factory=list)
    is_ambiguous: bool = False
    ambiguity_count: int = 0


class FuzzyMaterialMatcher:
    """Fuzzy matcher for material names with Spanish language support."""

    # Spanish abbreviations and their likely expansions
    ABBREVIATION_MAP = {
        "seg": "seguridad",
        "sup": "superior",
        "inf": "inferior",
        "párb": "párbol",
        "nav": "navegación",
        "seco": "seco",
        "mma": "mm a",
        "ac": "alternada",
        "dc": "directa",
        "kw": "kilovatio",
        "kva": "kilovoltio",
        "hp": "caballos",
    }

    def __init__(
        self,
        materials: list[Material],
        config: Optional[FuzzyMatchConfig] = None,
    ):
        """Initialize the matcher with a list of materials.

        Args:
            materials: List of Material objects from the index
            config: FuzzyMatchConfig for tuning behavior
        """
        self.materials = materials
        self.config = config or FuzzyMatchConfig()

        # Build normalized index for faster lookups
        self.normalized_index = [
            self._normalize_text(m.name) for m in materials
        ]

    def match(self, query: str) -> FuzzyMatchResult:
        """Find the best matching material for a query string.

        Args:
            query: User input (potentially with typos, abbreviations, etc.)

        Returns:
            FuzzyMatchResult with best match, all candidates, and ambiguity info
        """
        if not query or not query.strip():
            return FuzzyMatchResult()

        # Normalize query
        normalized_query = self._normalize_text(query)

        # Score all materials
        candidates = []
        for i, material in enumerate(self.materials):
            normalized_name = self.normalized_index[i]

            # Calculate component scores
            token_score = self._calculate_token_score(
                normalized_query, normalized_name
            )
            sequence_score = self._calculate_sequence_score(
                normalized_query, normalized_name
            )

            # Composite score
            overall_score = (
                self.config.token_weight * token_score
                + self.config.sequence_weight * sequence_score
            )

            if overall_score > 0.0:
                matched_tokens, missing_tokens = (
                    self._get_token_analysis(
                        normalized_query, normalized_name
                    )
                )

                candidate = FuzzyCandidate(
                    material=material,
                    score=overall_score,
                    token_score=token_score,
                    sequence_score=sequence_score,
                    matched_tokens=matched_tokens,
                    missing_tokens=missing_tokens,
                    reason=(
                        f"token={token_score:.2f}, "
                        f"seq={sequence_score:.2f}"
                    ),
                )
                candidates.append(candidate)

        # Sort by score (descending)
        candidates.sort(key=lambda c: c.score, reverse=True)

        # Detect ambiguity
        ambiguous_count = sum(
            1
            for c in candidates
            if c.score >= self.config.ambiguity_threshold
        )
        is_ambiguous = ambiguous_count > 1

        # Get top N
        top_candidates = candidates[: self.config.top_n]

        result = FuzzyMatchResult(
            best_match=top_candidates[0] if top_candidates else None,
            all_candidates=top_candidates,
            is_ambiguous=is_ambiguous,
            ambiguity_count=ambiguous_count,
        )

        return result

    def match_multiple(
        self, queries: list[str]
    ) -> dict[str, FuzzyMatchResult]:
        """Match multiple queries at once.

        Args:
            queries: List of query strings

        Returns:
            Dictionary mapping query → FuzzyMatchResult
        """
        return {query: self.match(query) for query in queries}

    def _normalize_text(self, text: str) -> str:
        """Normalize text for matching.

        Handles:
        - Diacritic removal (á → a)
        - Lowercase conversion
        - Whitespace normalization
        - Special character handling
        """
        text_lower = text.lower().strip()

        # Remove diacritics
        if self.config.normalize_diacritics:
            text_lower = self._remove_diacritics(text_lower)

        # Expand abbreviations
        if self.config.abbreviation_expansion:
            text_lower = self._expand_abbreviations(text_lower)

        # Normalize whitespace
        text_lower = re.sub(r"\s+", " ", text_lower)

        # Remove punctuation but keep word boundaries
        text_lower = re.sub(r"[^\w\s]", " ", text_lower)

        return text_lower

    @staticmethod
    def _remove_diacritics(text: str) -> str:
        """Remove diacritical marks from text.

        Examples:
            "Válvula" → "valvula"
            "años" → "anos"
        """
        nfd = unicodedata.normalize("NFD", text)
        return "".join(
            c for c in nfd if unicodedata.category(c) != "Mn"
        )

    def _expand_abbreviations(self, text: str) -> str:
        """Expand Spanish abbreviations in text.

        Examples:
            "seg.sup." → "seguridad superior"
            "mma t" → "mm a t"
        """
        text = text.lower()

        # Replace known abbreviations (match with or without period)
        for abbr, expansion in self.ABBREVIATION_MAP.items():
            # Match abbreviation with optional period - handles "seg" and "seg."
            pattern = rf"\b{re.escape(abbr)}\.?"
            text = re.sub(pattern, expansion, text)

        return text

    def _calculate_token_score(
        self, query: str, target: str
    ) -> float:
        """Calculate score based on token (word) matching.

        Splits both strings into tokens and checks:
        - How many query tokens appear in target
        - How well token substrings match

        Returns:
            Score [0.0-1.0]
        """
        query_tokens = query.split()
        target_tokens = target.split()

        if not query_tokens:
            return 0.0

        matched = 0
        for query_token in query_tokens:
            for target_token in target_tokens:
                # Token substring matching
                ratio = difflib.SequenceMatcher(
                    None, query_token, target_token
                ).ratio()
                if ratio >= self.config.token_ratio_threshold:
                    matched += 1
                    break

        # Score: fraction of query tokens found
        token_match_ratio = matched / len(query_tokens)

        # Bonus if all tokens found in order
        order_bonus = (
            0.1
            if self._tokens_in_order(query_tokens, target_tokens)
            else 0.0
        )

        return min(1.0, token_match_ratio + order_bonus)

    def _calculate_sequence_score(
        self, query: str, target: str
    ) -> float:
        """Calculate score based on full sequence matching.

        Uses SequenceMatcher for overall string similarity.

        Returns:
            Score [0.0-1.0]
        """
        return difflib.SequenceMatcher(None, query, target).ratio()

    def _get_token_analysis(
        self, query: str, target: str
    ) -> tuple[list[str], list[str]]:
        """Analyze which tokens matched and which are missing.

        Returns:
            (matched_tokens, missing_tokens)
        """
        query_tokens = query.split()
        target_tokens = target.split()

        matched = []
        missing = []

        for query_token in query_tokens:
            found = False
            for target_token in target_tokens:
                ratio = difflib.SequenceMatcher(
                    None, query_token, target_token
                ).ratio()
                if ratio >= self.config.token_ratio_threshold:
                    matched.append(query_token)
                    found = True
                    break
            if not found:
                missing.append(query_token)

        return matched, missing

    @staticmethod
    def _tokens_in_order(
        query_tokens: list[str], target_tokens: list[str]
    ) -> bool:
        """Check if query tokens appear in target in the same order.

        Example:
            query_tokens = ["valve", "safety"]
            target_tokens = ["safety", "valve", "part"]
            → False (order reversed)

            query_tokens = ["safety", "valve"]
            target_tokens = ["safety", "relief", "valve"]
            → True (same relative order)
        """
        if not query_tokens:
            return True

        last_idx = -1
        for query_token in query_tokens:
            # Find approximate match in target
            found = False
            for i, target_token in enumerate(
                target_tokens[last_idx + 1 :], start=last_idx + 1
            ):
                ratio = difflib.SequenceMatcher(
                    None, query_token, target_token
                ).ratio()
                if ratio >= 0.75:  # High threshold for order checking
                    last_idx = i
                    found = True
                    break
            if not found:
                return False

        return True


class MaterialIndexMatcher:
    """High-level interface for matching queries against a Material Index."""

    def __init__(self, materials: list[Material]):
        """Initialize with a list of materials."""
        self.materials = materials
        self.matcher = FuzzyMaterialMatcher(materials)

    def find_by_name(
        self, name_query: str, top_n: int = 5
    ) -> FuzzyMatchResult:
        """Find material(s) by name query.

        Args:
            name_query: Name or partial name to search for
            top_n: Number of candidates to return

        Returns:
            FuzzyMatchResult with matching materials
        """
        # Temporarily set top_n
        old_top_n = self.matcher.config.top_n
        self.matcher.config.top_n = top_n

        result = self.matcher.match(name_query)

        self.matcher.config.top_n = old_top_n
        return result

    def is_ambiguous(self, name_query: str) -> bool:
        """Check if a name query is ambiguous (multiple good matches).

        Args:
            name_query: Name to check

        Returns:
            True if multiple materials match above ambiguity threshold
        """
        result = self.matcher.match(name_query)
        return result.is_ambiguous

    def get_ambiguous_materials(
        self, name_query: str
    ) -> list[Material]:
        """Get all materials that match above ambiguity threshold.

        Args:
            name_query: Name to check

        Returns:
            List of ambiguous matching materials
        """
        result = self.matcher.match(name_query)
        return [
            c.material
            for c in result.all_candidates
            if c.score >= self.matcher.config.ambiguity_threshold
        ]
