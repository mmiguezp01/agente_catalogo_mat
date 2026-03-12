"""LLM client wrapper for knowledge-base-only reasoning."""

import json
import logging
import os
import re
from typing import Optional, Tuple

from .prompts import (
    CONFIDENCE_EXTRACTION_PROMPT,
    SPECIFICATION_PROMPT_TEMPLATE,
    SYSTEM_PROMPT_KB_ONLY,
)

logger = logging.getLogger(__name__)


class LLMClient:
    """Wrapper for LLM-based specification summarization.
    
    Provides knowledge-base-constrained reasoning using various LLM providers
    (Gemini, Llama, OpenAI, Databricks, etc.).
    
    Args:
        model: Model name (e.g., "gemini-pro", "llama-2-70b", "gpt-4")
        api_key: API key for the provider
        provider: Provider name (auto-detected from model name if not specified)
        temperature: Sampling temperature (0.0-1.0, default 0.3 for consistency)
        max_tokens: Maximum tokens in response (default 1500)
        timeout: Request timeout in seconds (default 30)
    """

    SUPPORTED_PROVIDERS = {
        "gemini": {
            "models": ["gemini-pro", "gemini-1.5", "gemini-1.5-pro"],
            "base": "https://generativelanguage.googleapis.com",
        },
        "llama": {
            "models": ["llama-2", "llama-2-70b", "llama-3", "meta-llama"],
            "base": "https://api.together.xyz/inference",
        },
        "openai": {
            "models": ["gpt-4", "gpt-3.5-turbo", "gpt-4-turbo"],
            "base": "https://api.openai.com/v1",
        },
        "databricks": {
            "models": ["dbrx-instruct"],
            "base": "https://api.databricks.com",
        },
        "databricks-foundation-models": {
            "models": [
                "databricks-llama-2-70b",
                "databricks-llama2-70b",
                "databricks-mpt",
                "databricks-dbrx",
                "foundation-models",  # Generic Foundation Models endpoint
            ],
            "base": "/Foundation-Models",
        },
    }

    def __init__(
        self,
        model: str = "gemini-pro",
        api_key: Optional[str] = None,
        provider: Optional[str] = None,
        temperature: float = 0.3,
        max_tokens: int = 1500,
        timeout: int = 30,
    ):
        """Initialize LLM client."""
        self.model = model
        self.api_key = api_key
        self.temperature = temperature
        self.max_tokens = max_tokens
        self.timeout = timeout
        
        # Auto-detect provider
        if provider:
            self.provider = provider
        else:
            self.provider = self._detect_provider(model)
        
        self._client = None  # Will be initialized lazily
        self._is_initialized = False
        
        logger.info(
            f"Initialized LLMClient: model={model}, "
            f"provider={self.provider}, temp={temperature}"
        )

    def _detect_provider(self, model: str) -> str:
        """Auto-detect provider from model name.
        
        Args:
            model: Model name
            
        Returns:
            Provider name or 'unknown'
        """
        model_lower = model.lower()
        
        # Check for explicit Databricks models first (exact or prefix matches)
        databricks_keywords = ["databricks-", "foundation-models"]
        is_databricks_model = any(kw in model_lower for kw in databricks_keywords)
        
        if is_databricks_model:
            # Verify it's in the Databricks Foundation Models list
            for provider_model in self.SUPPORTED_PROVIDERS.get(
                "databricks-foundation-models", {}
            ).get("models", []):
                if provider_model in model_lower:
                    return "databricks-foundation-models"
        
        # Check all other providers
        for provider, config in self.SUPPORTED_PROVIDERS.items():
            if provider == "databricks-foundation-models":
                continue  # Skip Databricks Foundation unless explicitly matched above
            for provider_model in config["models"]:
                if provider_model in model_lower:
                    return provider
        
        # Fallback: check if in Databricks environment and model matches foundation models
        is_databricks_env = os.getenv("DATABRICKS_HOST") or os.getenv("DATABRICKS_TOKEN")
        if is_databricks_env:
            for provider_model in self.SUPPORTED_PROVIDERS.get(
                "databricks-foundation-models", {}
            ).get("models", []):
                if provider_model in model_lower:
                    return "databricks-foundation-models"
        
        logger.warning(f"Unknown provider for model {model}")
        return "unknown"

    def initialize(self) -> None:
        """Initialize the LLM client connection.
        
        This should be called before making requests if using real API calls.
        For testing, this can be mocked.
        
        Raises:
            RuntimeError: If initialization fails
        """
        try:
            if not self.api_key:
                logger.warning(
                    "No API key provided. LLM operations will fail."
                )
            
            # Provider-specific initialization
            if self.provider == "gemini":
                self._initialize_gemini()
            elif self.provider == "openai":
                self._initialize_openai()
            elif self.provider == "llama":
                self._initialize_llama()
            elif self.provider == "databricks":
                self._initialize_databricks()
            elif self.provider == "databricks-foundation-models":
                self._initialize_databricks_foundation_models()
            else:
                logger.warning(f"No initialization for provider: {self.provider}")
            
            self._is_initialized = True
            logger.info(f"✓ Initialized {self.provider} client")
            
        except Exception as e:
            logger.error(f"Failed to initialize LLM client: {e}")
            raise RuntimeError(f"Failed to initialize LLM client: {e}")

    def _initialize_gemini(self) -> None:
        """Initialize Google Gemini client."""
        try:
            import google.generativeai as genai
            
            genai.configure(api_key=self.api_key)
            self._client = genai.GenerativeModel(self.model)
            
        except ImportError:
            logger.warning("google-generativeai not installed")

    def _initialize_openai(self) -> None:
        """Initialize OpenAI client."""
        try:
            import openai
            
            openai.api_key = self.api_key
            self._client = openai  # Store module for later use
            
        except ImportError:
            logger.warning("openai package not installed")

    def _initialize_llama(self) -> None:
        """Initialize Llama/Together API client."""
        try:
            import together
            
            together.api_key = self.api_key
            self._client = together
            
        except ImportError:
            logger.warning("together package not installed")

    def _initialize_databricks(self) -> None:
        """Initialize Databricks client."""
        try:
            import databricks.sdk as dbx
            
            self._client = dbx.WorkspaceClient(
                token=self.api_key,
                host="https://api.databricks.com",
            )
            
        except ImportError:
            logger.warning("databricks-sdk not installed")

    def _initialize_databricks_foundation_models(self) -> None:
        """Initialize Databricks Foundation Models (MLflow).
        
        In Databricks notebooks, Foundation Models are accessed via
        MLflow Deployments API automatically. No special initialization needed.
        """
        try:
            # Try to import mlflow for Foundation Models API
            import mlflow
            self._client = mlflow  # Store for later use
            logger.info("✓ MLflow available for Databricks Foundation Models")
        except ImportError:
            logger.warning(
                "mlflow not installed. Foundation Models requests will use HTTP"
            )
            self._client = None  # Will use HTTP fallback

    def summarize_specifications(
        self,
        documents_text: str,
        sap_code: str,
    ) -> Tuple[str, float]:
        """Summarize material specifications from documents using LLM.
        
        Args:
            documents_text: Concatenated text from all documents
            sap_code: Material SAP code (for context)
            
        Returns:
            Tuple of (answer_text, confidence_score)
            
        Raises:
            RuntimeError: If summarization fails
        """
        try:
            logger.info(f"Summarizing specs for SAP {sap_code}")
            
            if not documents_text or not documents_text.strip():
                logger.warning(f"No document text for SAP {sap_code}")
                return (
                    f"No specifications available for SAP {sap_code}.",
                    0.0,
                )
            
            # Prepare prompt
            user_prompt = SPECIFICATION_PROMPT_TEMPLATE.format(
                sap_code=sap_code,
                documents_text=documents_text[:4000],  # Limit to avoid token overflow
            )
            
            # Call LLM
            if self._client:
                answer = self._call_llm(
                    system_prompt=SYSTEM_PROMPT_KB_ONLY,
                    user_prompt=user_prompt,
                )
            else:
                # Fallback: extract key info without LLM
                answer = self._fallback_extraction(documents_text, sap_code)
            
            # Extract confidence
            confidence = self._extract_confidence(answer)
            
            logger.debug(
                f"Summarization complete: "
                f"answer_len={len(answer)}, confidence={confidence}"
            )
            
            return answer, confidence
            
        except Exception as e:
            logger.error(f"Summarization failed: {e}")
            raise RuntimeError(f"Summarization failed: {e}")

    def _call_llm(
        self, system_prompt: str, user_prompt: str
    ) -> str:
        """Call the LLM with given prompts.
        
        Args:
            system_prompt: System/context prompt
            user_prompt: User prompt
            
        Returns:
            LLM response text
        """
        try:
            if self.provider == "gemini" and self._client:
                # Gemini API
                full_prompt = f"{system_prompt}\n\n{user_prompt}"
                response = self._client.generate_content(
                    full_prompt,
                    generation_config=dict(
                        temperature=self.temperature,
                        max_output_tokens=self.max_tokens,
                    ),
                )
                return response.text
            
            elif self.provider == "openai" and self._client:
                # OpenAI API
                response = self._client.ChatCompletion.create(
                    model=self.model,
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                    temperature=self.temperature,
                    max_tokens=self.max_tokens,
                    request_timeout=self.timeout,
                )
                return response.choices[0].message.content
            
            elif self.provider == "databricks-foundation-models":
                # Databricks Foundation Models via MLflow API
                return self._call_databricks_foundation_models(
                    system_prompt, user_prompt
                )
            
            else:
                # Provider not configured
                logger.warning(
                    f"No LLM call implementation for {self.provider}"
                )
                return ""
                
        except Exception as e:
            logger.error(f"LLM call failed: {e}")
            raise RuntimeError(f"LLM call failed: {e}")

    def _call_databricks_foundation_models(
        self, system_prompt: str, user_prompt: str
    ) -> str:
        """Call Databricks Foundation Models via MLflow Deployments API.
        
        In Databricks notebooks, Foundation Models are accessed through
        the built-in /Foundation-Models endpoint. This method handles both:
        - MLflow API calls (preferred in notebooks)
        - HTTP direct calls (fallback)
        
        Args:
            system_prompt: System/context prompt
            user_prompt: User prompt
            
        Returns:
            LLM response text
        """
        try:
            # Try MLflow API first (available in Databricks notebooks)
            if self._client and hasattr(self._client, "deployments"):
                try:
                    logger.debug("Using MLflow Deployments API")
                    response = self._client.deployments.predict(
                        endpoint=f"/Foundation-Models/{self.model}",
                        inputs={
                            "messages": [
                                {"role": "system", "content": system_prompt},
                                {"role": "user", "content": user_prompt},
                            ],
                            "temperature": self.temperature,
                            "max_tokens": self.max_tokens,
                        },
                    )
                    
                    # Extract response text from MLflow response
                    if isinstance(response, dict):
                        # Handle different response formats
                        if "choices" in response and len(response["choices"]) > 0:
                            return response["choices"][0].get("message", {}).get("content", "")
                        elif "text" in response:
                            return response["text"]
                        elif "message" in response:
                            return response["message"]
                        # Fallback: try to parse as-is
                        return str(response)
                    return str(response)
                    
                except Exception as mlflow_error:
                    logger.warning(f"MLflow API failed: {mlflow_error}, trying HTTP")
            
            # Fallback: Use HTTP request to Databricks REST API
            logger.debug("Using Databricks REST API for Foundation Models")
            import requests
            
            # Get Databricks host and token from environment
            host = os.getenv("DATABRICKS_HOST")
            token = os.getenv("DATABRICKS_TOKEN")
            
            if not host or not token:
                raise ValueError(
                    "DATABRICKS_HOST and DATABRICKS_TOKEN environment variables required "
                    "for Databricks Foundation Models"
                )
            
            # Call Foundation Models endpoint
            url = f"{host}/api/2.0/dnc/chat/completions"
            headers = {
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
            }
            payload = {
                "model": self.model,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                "temperature": self.temperature,
                "max_tokens": self.max_tokens,
            }
            
            response = requests.post(
                url, headers=headers, json=payload, timeout=self.timeout
            )
            response.raise_for_status()
            
            result = response.json()
            if "choices" in result and len(result["choices"]) > 0:
                return result["choices"][0].get("message", {}).get("content", "")
            
            return str(result)
            
        except Exception as e:
            logger.error(f"Databricks Foundation Models call failed: {e}")
            raise RuntimeError(f"Databricks Foundation Models call failed: {e}")

    def _fallback_extraction(
        self, documents_text: str, sap_code: str
    ) -> str:
        """Fallback: Extract key specifications without LLM.
        
        Simple extraction when LLM is unavailable.
        
        Args:
            documents_text: Document text
            sap_code: SAP code
            
        Returns:
            Extracted specifications
        """
        logger.info(f"Using fallback extraction for SAP {sap_code}")
        
        answer = f"Specifications for SAP {sap_code}:\n\n"
        
        # Extract key sections
        sections = [
            "specification", "spec", "technical", "feature",
            "property", "dimension", "weight", "material",
        ]
        
        lines = documents_text.split("\n")
        extracted_lines = []
        
        for i, line in enumerate(lines):
            if any(section in line.lower() for section in sections):
                # Include this line and next few lines
                extracted_lines.append(line)
                for j in range(1, 3):
                    if i + j < len(lines):
                        extracted_lines.append(lines[i + j])
        
        if extracted_lines:
            answer += "\n".join(extracted_lines[:500])  # Limit size
        else:
            answer += documents_text[:1000]  # Use first 1000 chars as fallback
        
        answer += "\n\n[Information extracted from documents - no LLM available]"
        
        return answer

    def _extract_confidence(self, answer: str) -> float:
        """Extract confidence score from LLM response.
        
        Looks for confidence indicators in the answer.
        
        Args:
            answer: LLM response text
            
        Returns:
            Confidence score (0.0-1.0)
        """
        # Look for explicit confidence score in response
        confidence_patterns = [
            r"confidence[:\s]+([0-1]\.\d+)",
            r"score[:\s]+([0-1]\.\d+)",
            r"(\d\.\d+)\s*(?:confidence|certainty)",
        ]
        
        for pattern in confidence_patterns:
            match = re.search(pattern, answer.lower())
            if match:
                try:
                    confidence = float(match.group(1))
                    return min(1.0, max(0.0, confidence))  # Clamp to [0,1]
                except (ValueError, IndexError):
                    pass
        
        # Default confidence based on answer length and quality
        if not answer or len(answer) < 10:
            return 0.0
        elif "information not available" in answer.lower():
            return 0.3
        elif "partial" in answer.lower() or "incomplete" in answer.lower():
            return 0.6
        else:
            return 0.8  # Default confidence if no issues detected

    def get_stats(self) -> dict:
        """Get client statistics and configuration.
        
        Returns:
            Dictionary with client info
        """
        return {
            "model": self.model,
            "provider": self.provider,
            "temperature": self.temperature,
            "max_tokens": self.max_tokens,
            "is_initialized": self._is_initialized,
            "has_api_key": bool(self.api_key),
        }

    def __str__(self) -> str:
        """Return string representation."""
        return (
            f"LLMClient(model={self.model}, "
            f"provider={self.provider}, init={self._is_initialized})"
        )

    def __repr__(self) -> str:
        """Return detailed representation."""
        return str(self)
