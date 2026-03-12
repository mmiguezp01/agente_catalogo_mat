"""Tests for fuzzy matching module."""

import pytest

from src.fuzzy_matcher import (
    FuzzyCandidate,
    FuzzyMatchConfig,
    FuzzyMaterialMatcher,
    FuzzyMatchResult,
    MaterialIndexMatcher,
)
from src.models.document import Material


class TestFuzzyMatchConfig:
    """Tests for FuzzyMatchConfig."""

    def test_default_config(self) -> None:
        """Test default configuration values."""
        config = FuzzyMatchConfig()

        assert config.token_ratio_threshold == 0.75
        assert config.sequence_ratio_threshold == 0.65
        assert config.ambiguity_threshold == 0.70
        assert config.token_weight == 0.6
        assert config.sequence_weight == 0.4

    def test_custom_config(self) -> None:
        """Test custom configuration."""
        config = FuzzyMatchConfig(
            token_weight=0.7,
            sequence_weight=0.3,
            ambiguity_threshold=0.75,
        )

        assert config.token_weight == 0.7
        assert config.sequence_weight == 0.3
        assert config.ambiguity_threshold == 0.75


class TestDiacriticNormalization:
    """Tests for diacritic removal."""

    def test_remove_accents_spanish(self) -> None:
        """Test removal of Spanish accents."""
        matcher = FuzzyMaterialMatcher([])

        assert matcher._remove_diacritics("Válvula") == "Valvula"
        assert matcher._remove_diacritics("años") == "anos"
        assert matcher._remove_diacritics("españa") == "espana"

    def test_preserve_non_diacritics(self) -> None:
        """Test that non-diacritic characters are preserved."""
        matcher = FuzzyMaterialMatcher([])

        assert matcher._remove_diacritics("motor") == "motor"
        assert matcher._remove_diacritics("123") == "123"


class TestAbbreviationExpansion:
    """Tests for abbreviation expansion."""

    def test_expand_single_abbreviation(self) -> None:
        """Test expansion of single abbreviation."""
        matcher = FuzzyMaterialMatcher([])

        result = matcher._expand_abbreviations("seg")
        assert "seguridad" in result

    def test_expand_multiple_abbreviations(self) -> None:
        """Test expansion of multiple abbreviations."""
        matcher = FuzzyMaterialMatcher([])

        result = matcher._expand_abbreviations("seg sup")
        # Both seg and sup should be expanded in the result
        assert "seguridad" in result
        assert "superior" in result

    def test_expand_with_periods(self) -> None:
        """Test that abbreviations with or without periods are handled."""
        matcher = FuzzyMaterialMatcher([])

        result_with_period = matcher._expand_abbreviations("seg.")
        result_without_period = matcher._expand_abbreviations("seg")

        assert "seguridad" in result_with_period
        assert "seguridad" in result_without_period

    def test_expand_mma_abbreviation(self) -> None:
        """Test MMA abbreviation expansion."""
        matcher = FuzzyMaterialMatcher([])

        result = matcher._expand_abbreviations("mma")
        assert "mm" in result


class TestTokenMatching:
    """Tests for token-based matching."""

    def test_single_token_match(self) -> None:
        """Test matching single token."""
        matcher = FuzzyMaterialMatcher([])

        score = matcher._calculate_token_score("valve", "valve assembly")
        assert score > 0.5

    def test_all_tokens_match(self) -> None:
        """Test matching when all tokens match."""
        matcher = FuzzyMaterialMatcher([])

        score = matcher._calculate_token_score(
            "safety valve", "safety relief valve"
        )
        assert score > 0.7

    def test_no_tokens_match(self) -> None:
        """Test when no tokens match."""
        matcher = FuzzyMaterialMatcher([])

        score = matcher._calculate_token_score("pump", "valve assembly")
        assert score == 0.0

    def test_partial_token_match(self) -> None:
        """Test partial token matching with fuzzy token similarity."""
        matcher = FuzzyMaterialMatcher([])

        # "valbula" should match "valvula" due to high sequence similarity
        score = matcher._calculate_token_score("valbula", "valvula")
        assert score > 0.5


class TestSequenceMatching:
    """Tests for sequence-based matching."""

    def test_exact_sequence_match(self) -> None:
        """Test exact sequence match."""
        matcher = FuzzyMaterialMatcher([])

        score = matcher._calculate_sequence_score("valve", "valve")
        assert score == 1.0

    def test_partial_sequence_match(self) -> None:
        """Test partial sequence match."""
        matcher = FuzzyMaterialMatcher([])

        score = matcher._calculate_sequence_score("valve", "valves")
        assert 0.8 < score < 1.0

    def test_no_sequence_match(self) -> None:
        """Test when sequences don't match."""
        matcher = FuzzyMaterialMatcher([])

        score = matcher._calculate_sequence_score("pump", "valve")
        assert 0.0 <= score < 0.3


class TestTextNormalization:
    """Tests for text normalization."""

    def test_normalize_case(self) -> None:
        """Test case normalization."""
        matcher = FuzzyMaterialMatcher([])

        result = matcher._normalize_text("VÁLVULA SEGURIDAD")
        assert result == result.lower()

    def test_normalize_diacritics(self) -> None:
        """Test diacritic normalization."""
        matcher = FuzzyMaterialMatcher([])

        result = matcher._normalize_text("Válvula")
        assert "á" not in result
        assert "valvula" in result

    def test_normalize_abbreviations(self) -> None:
        """Test abbreviation expansion during normalization."""
        matcher = FuzzyMaterialMatcher([])

        result = matcher._normalize_text("válvula seg sup")
        # All should be expanded: válvula, seg→seguridad, sup→superior
        assert "valvula" in result
        assert "seguridad" in result
        assert "superior" in result

    def test_normalize_whitespace(self) -> None:
        """Test whitespace normalization."""
        matcher = FuzzyMaterialMatcher([])

        result = matcher._normalize_text("valve   assembly")
        assert "  " not in result

    def test_normalize_punctuation(self) -> None:
        """Test punctuation removal."""
        matcher = FuzzyMaterialMatcher([])

        result = matcher._normalize_text("valve.assembly")
        assert "." not in result


class TestFuzzyMaterialMatcher:
    """Tests for FuzzyMaterialMatcher with real materials."""

    @pytest.fixture
    def materials(self) -> list[Material]:
        """Create test materials."""
        return [
            Material(sap_code="1102214", name="Válvula seg.sup. párbol nav.seco MMA t"),
            Material(sap_code="2045001", name="Motor AC 1.5 kW"),
            Material(sap_code="3001500", name="Motor DC 24V"),
            Material(sap_code="4002700", name="Bearing Assembly"),
        ]

    @pytest.fixture
    def matcher(self, materials: list[Material]) -> FuzzyMaterialMatcher:
        """Create matcher with test materials."""
        return FuzzyMaterialMatcher(materials)

    def test_exact_match(self, matcher: FuzzyMaterialMatcher) -> None:
        """Test exact material name match."""
        result = matcher.match("Válvula seg.sup. párbol nav.seco MMA t")

        assert result.best_match is not None
        assert result.best_match.score == 1.0

    def test_fuzzy_match_with_typo(
        self, matcher: FuzzyMaterialMatcher
    ) -> None:
        """Test fuzzy matching with spelling errors."""
        result = matcher.match("valbula seguridad")

        assert result.best_match is not None
        assert (
            "válvula"
            in result.best_match.material.name.lower()
        )

    def test_abbreviation_match(
        self, matcher: FuzzyMaterialMatcher
    ) -> None:
        """Test matching with abbreviations."""
        result = matcher.match("valbula seg.sup. MMA")

        assert result.best_match is not None
        assert (
            "válvula"
            in result.best_match.material.name.lower()
        )

    def test_partial_name_match(
        self, matcher: FuzzyMaterialMatcher
    ) -> None:
        """Test matching with partial name."""
        result = matcher.match("motor ac")

        assert result.best_match is not None
        assert "motor" in result.best_match.material.name.lower()

    def test_ambiguous_query_motors(
        self, matcher: FuzzyMaterialMatcher
    ) -> None:
        """Test ambiguous query matching multiple motors."""
        result = matcher.match("motor")

        # Should be ambiguous between Motor AC and Motor DC
        assert result.is_ambiguous
        assert result.ambiguity_count == 2

    def test_top_n_candidates(
        self, matcher: FuzzyMaterialMatcher
    ) -> None:
        """Test returning top N candidates."""
        result = matcher.match("motor")

        assert len(result.all_candidates) >= 1
        # Candidates should be sorted by score
        if len(result.all_candidates) > 1:
            assert (
                result.all_candidates[0].score
                >= result.all_candidates[1].score
            )

    def test_no_match(self, matcher: FuzzyMaterialMatcher) -> None:
        """Test when no match is found."""
        result = matcher.match("completely random text xyz")

        # May or may not have a best_match depending on thresholds
        # but it shouldn't be ambiguous
        assert not result.is_ambiguous

    def test_empty_query(self, matcher: FuzzyMaterialMatcher) -> None:
        """Test empty query."""
        result = matcher.match("")

        assert result.best_match is None
        assert result.all_candidates == []

    def test_whitespace_query(self, matcher: FuzzyMaterialMatcher) -> None:
        """Test whitespace-only query."""
        result = matcher.match("   \n  \t  ")

        assert result.best_match is None

    def test_candidate_scoring(
        self, matcher: FuzzyMaterialMatcher
    ) -> None:
        """Test that candidates have proper scoring."""
        result = matcher.match("motor")

        for candidate in result.all_candidates:
            assert 0.0 <= candidate.score <= 1.0
            assert 0.0 <= candidate.token_score <= 1.0
            assert 0.0 <= candidate.sequence_score <= 1.0

    def test_token_analysis(
        self, matcher: FuzzyMaterialMatcher
    ) -> None:
        """Test token analysis tracks matched and missing tokens."""
        result = matcher.match("motor ac reliability")

        if result.best_match:
            candidate = result.best_match
            # motor and ac should be matched, reliability may not be
            assert "motor" in [t.lower() for t in candidate.matched_tokens]


class TestMaterialIndexMatcher:
    """Tests for high-level MaterialIndexMatcher."""

    @pytest.fixture
    def materials(self) -> list[Material]:
        """Create test materials."""
        return [
            Material(sap_code="1102214", name="Válvula seg.sup. párbol nav.seco MMA t"),
            Material(sap_code="2045001", name="Motor AC 1.5 kW"),
            Material(sap_code="3001500", name="Motor DC 24V"),
        ]

    @pytest.fixture
    def index_matcher(
        self, materials: list[Material]
    ) -> MaterialIndexMatcher:
        """Create index matcher."""
        return MaterialIndexMatcher(materials)

    def test_find_by_name(
        self, index_matcher: MaterialIndexMatcher
    ) -> None:
        """Test finding material by name."""
        result = index_matcher.find_by_name("motor ac")

        assert result.best_match is not None
        assert "motor" in result.best_match.material.name.lower()

    def test_is_ambiguous(
        self, index_matcher: MaterialIndexMatcher
    ) -> None:
        """Test ambiguity detection."""
        is_ambiguous = index_matcher.is_ambiguous("motor")

        # Should be ambiguous between Motor AC and Motor DC
        assert is_ambiguous

    def test_is_not_ambiguous(
        self, index_matcher: MaterialIndexMatcher
    ) -> None:
        """Test non-ambiguous query."""
        is_ambiguous = index_matcher.is_ambiguous("válvula")

        # Should not be ambiguous (only one valve)
        assert not is_ambiguous

    def test_get_ambiguous_materials(
        self, index_matcher: MaterialIndexMatcher
    ) -> None:
        """Test getting all ambiguous materials."""
        materiais = index_matcher.get_ambiguous_materials("motor")

        # Should return Motor AC and Motor DC
        assert len(materiais) == 2

    def test_get_ambiguous_materials_none(
        self, index_matcher: MaterialIndexMatcher
    ) -> None:
        """Test getting ambiguous materials when none exist."""
        # Use a more specific query to get a single material above threshold
        materiais = index_matcher.get_ambiguous_materials("motor ac 1.5")

        # Should return only one material (Motor AC 1.5 kW)
        assert len(materiais) <= 1


class TestRealWorldSpanishExamples:
    """Tests with real-world Spanish material names."""

    @pytest.fixture
    def spanish_materials(self) -> list[Material]:
        """Create test materials with Spanish names."""
        return [
            Material(
                sap_code="1102214",
                name="Válvula seguridad superior párbol navegación seco MMA tuerca",
            ),
            Material(
                sap_code="1102215",
                name="Válvula seguridad inferior párbol navegación seco MMA tuerca",
            ),
            Material(
                sap_code="2045001",
                name="Motor alternada 1.5 kilovatio",
            ),
            Material(
                sap_code="3001500",
                name="Motor directa 24 voltios",
            ),
        ]

    def test_typo_in_spanish_name(
        self, spanish_materials: list[Material]
    ) -> None:
        """Test with typo in Spanish name."""
        matcher = FuzzyMaterialMatcher(spanish_materials)

        # "valbula" instead of "válvula"
        result = matcher.match("valbula seguridad MMA t")

        assert result.best_match is not None
        # Score should be decent but not extremely high due to typo and token omissions
        assert result.best_match.score > 0.65

    def test_abbreviation_in_spanish(
        self, spanish_materials: list[Material]
    ) -> None:
        """Test abbreviation matching for Spanish."""
        matcher = FuzzyMaterialMatcher(spanish_materials)

        # Using abbreviations
        result = matcher.match("valbula seg.sup. MMA")

        assert result.best_match is not None
        assert "superior" in result.best_match.material.name.lower()

    def test_ambiguous_spanish_names(
        self, spanish_materials: list[Material]
    ) -> None:
        """Test ambiguity with Spanish names."""
        matcher = FuzzyMaterialMatcher(spanish_materials)

        # Both superior and inferior valves match
        result = matcher.match("válvula seguridad MMA")

        assert result.is_ambiguous
        assert result.ambiguity_count >= 2

    def test_partial_spanish_match(
        self, spanish_materials: list[Material]
    ) -> None:
        """Test partial matching with Spanish."""
        matcher = FuzzyMaterialMatcher(spanish_materials)

        result = matcher.match("motor alternada")

        assert result.best_match is not None
        assert "1.5" in result.best_match.material.name


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
