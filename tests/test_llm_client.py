"""Tests for LLM client."""

import pytest
from unittest.mock import MagicMock, patch

from src.llm.llm_client import LLMClient


class TestLLMClient:
    """Tests for LLMClient class."""

    def test_init_default(self):
        """Test LLMClient initialization with defaults."""
        client = LLMClient()
        
        assert client.model == "gemini-pro"
        assert client.provider == "gemini"
        assert client.temperature == 0.3
        assert client.max_tokens == 1500
        assert not client._is_initialized

    def test_init_with_openai(self):
        """Test LLMClient initialization with OpenAI."""
        client = LLMClient(model="gpt-4", api_key="test-key")
        
        assert client.model == "gpt-4"
        assert client.provider == "openai"
        assert client.api_key == "test-key"

    def test_init_with_custom_provider(self):
        """Test LLMClient initialization with explicit provider."""
        client = LLMClient(
            model="custom-model",
            provider="databricks",
        )
        
        assert client.provider == "databricks"

    def test_detect_provider_gemini(self):
        """Test provider detection for Gemini."""
        client = LLMClient(model="gemini-1.5-pro")
        assert client.provider == "gemini"

    def test_detect_provider_llama(self):
        """Test provider detection for Llama."""
        client = LLMClient(model="llama-2-70b")
        assert client.provider == "llama"

    def test_detect_provider_openai(self):
        """Test provider detection for OpenAI."""
        client = LLMClient(model="gpt-4-turbo")
        assert client.provider == "openai"

    def test_detect_provider_unknown(self):
        """Test provider detection for unknown model."""
        client = LLMClient(model="unknown-model")
        assert client.provider == "unknown"

    def test_summarize_no_documents(self):
        """Test summarization with no documents."""
        client = LLMClient()
        
        answer, confidence = client.summarize_specifications("", "1102214")
        
        assert "No specifications available" in answer
        assert confidence == 0.0

    def test_summarize_with_fallback_extraction(self):
        """Test summarization with fallback (no LLM client)."""
        client = LLMClient()
        
        documents_text = (
            "Material: Valve\n"
            "Specifications:\n"
            "- Type: Safety Relief Valve\n"
            "- Pressure: 10 bar\n"
            "- Material: Stainless Steel"
        )
        
        answer, confidence = client.summarize_specifications(
            documents_text, "1102214"
        )
        
        assert "1102214" in answer
        assert len(answer) > 0
        assert 0.0 <= confidence <= 1.0

    def test_fallback_extraction_no_specs_found(self):
        """Test fallback extraction when no spec keywords found."""
        client = LLMClient()
        
        documents_text = "This is just random text without specifications."
        
        answer, confidence = client.summarize_specifications(
            documents_text, "2045001"
        )
        
        assert "2045001" in answer
        assert len(answer) > 0

    def test_extract_confidence_from_answer(self):
        """Test confidence extraction from answer text."""
        client = LLMClient()
        
        answer = "Based on the documents, the specification is... confidence: 0.85"
        confidence = client._extract_confidence(answer)
        
        assert 0.8 <= confidence <= 0.9

    def test_extract_confidence_defaults(self):
        """Test default confidence scores."""
        client = LLMClient()
        
        # No answer
        assert client._extract_confidence("") == 0.0
        
        # Information not available
        conf_na = client._extract_confidence(
            "Information not available in documentation"
        )
        assert conf_na == 0.3
        
        # Partial info
        conf_partial = client._extract_confidence(
            "Partial information about specification"
        )
        assert conf_partial == 0.6
        
        # Complete answer
        conf_complete = client._extract_confidence(
            "The specification is clearly stated as follows..."
        )
        assert conf_complete == 0.8

    def test_get_stats(self):
        """Test getting client statistics."""
        client = LLMClient(
            model="gpt-4",
            api_key="test-key",
            temperature=0.5,
        )
        
        stats = client.get_stats()
        
        assert stats["model"] == "gpt-4"
        assert stats["provider"] == "openai"
        assert stats["temperature"] == 0.5
        assert stats["max_tokens"] == 1500
        assert not stats["is_initialized"]
        assert stats["has_api_key"]

    def test_string_representation(self):
        """Test string representation."""
        client = LLMClient(model="gpt-4")
        
        str_repr = str(client)
        assert "LLMClient" in str_repr
        assert "gpt-4" in str_repr
        assert "openai" in str_repr

    def test_temperature_range(self):
        """Test temperature parameter."""
        client = LLMClient(temperature=0.9)
        assert client.temperature == 0.9
        
        client2 = LLMClient(temperature=0.0)
        assert client2.temperature == 0.0

    def test_max_tokens_parameter(self):
        """Test max_tokens parameter."""
        client = LLMClient(max_tokens=2000)
        assert client.max_tokens == 2000

    def test_timeout_parameter(self):
        """Test timeout parameter."""
        client = LLMClient(timeout=60)
        assert client.timeout == 60

    def test_fallback_extraction_limits_size(self):
        """Test that fallback extraction works with large documents."""
        client = LLMClient()
        
        # Very long document
        documents_text = "specification: " + ("x" * 10000)
        
        answer, confidence = client.summarize_specifications(
            documents_text, "1102214"
        )
        
        # Should successfully process without token overflow errors
        assert len(answer) > 0
        assert "1102214" in answer

    def test_confidence_with_explicit_score(self):
        """Test confidence extraction with explicit numeric scores."""
        client = LLMClient()
        
        answer = "Score: 0.92 for this answer"
        confidence = client._extract_confidence(answer)
        
        assert 0.9 <= confidence <= 0.95

    def test_confidence_clamping(self):
        """Test that confidence is clamped to [0, 1]."""
        client = LLMClient()
        
        # Confidence > 1.0 should be clamped
        answer = "Confidence: 1.5"
        confidence = client._extract_confidence(answer)
        
        assert confidence <= 1.0
        assert confidence >= 0.0

    def test_supported_providers_structure(self):
        """Test that supported providers have correct structure."""
        client = LLMClient()
        
        for provider, config in client.SUPPORTED_PROVIDERS.items():
            assert "models" in config
            assert "base" in config
            assert isinstance(config["models"], list)
            assert len(config["models"]) > 0

    def test_all_models_have_provider(self):
        """Test that all models in SUPPORTED_PROVIDERS are detectable."""
        client = LLMClient()
        
        for provider, config in client.SUPPORTED_PROVIDERS.items():
            for model in config["models"]:
                detected = client._detect_provider(model)
                assert detected == provider, f"Failed to detect {model}"

    def test_summarize_limits_document_text(self):
        """Test that summarize limits document text to avoid token overflow."""
        client = LLMClient()
        
        # Very long documents
        long_docs = "specification: " + ("x" * 5000)
        
        # Should not raise token limit error
        try:
            answer, confidence = client.summarize_specifications(
                long_docs, "1102214"
            )
            # Should complete successfully
            assert len(answer) > 0
        except RuntimeError as e:
            pytest.fail(f"Summarization failed with long documents: {e}")

    def test_no_api_key_warning(self):
        """Test that missing API key is handled gracefully."""
        # Should not raise error
        client = LLMClient(api_key=None)
        assert client.api_key is None
        
        # Summarization should still work with fallback
        docs = "Specification: test value"
        answer, conf = client.summarize_specifications(docs, "1102214")
        assert len(answer) > 0
