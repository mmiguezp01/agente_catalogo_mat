"""Rate limiting for LLM API calls to prevent hitting provider limits.

Implements token bucket algorithm with:
- Configurable requests per second per provider
- Exponential backoff for rate limit errors
- Request queuing and batching
- Statistics tracking

Example:
    limiter = RateLimiter(requests_per_second=10)
    
    # Wait for rate limit before making API call
    limiter.wait_if_needed("gemini-pro")
    result = llm_client.summarize_specifications(...)
    
    # Handle rate limit error
    wait_time = limiter.handle_rate_limit_error("gemini-pro")
    time.sleep(wait_time)
"""

import logging
import threading
import time
from dataclasses import dataclass, field
from typing import Optional

logger = logging.getLogger(__name__)


@dataclass
class RateLimitToken:
    """Token bucket for rate limiting."""
    provider: str
    max_tokens: float  # Max requests per second
    current_tokens: float = field(default_factory=lambda: 0.0)
    last_update: float = field(default_factory=time.time)
    requests_made: int = 0
    rate_limit_hits: int = 0
    backoff_until: float = 0.0
    
    def refill(self) -> None:
        """Refill tokens based on elapsed time."""
        now = time.time()
        elapsed = now - self.last_update
        
        # Add tokens based on elapsed time
        tokens_to_add = elapsed * self.max_tokens
        self.current_tokens = min(
            self.max_tokens,
            self.current_tokens + tokens_to_add
        )
        self.last_update = now
    
    def consume(self, tokens: float = 1.0) -> bool:
        """Try to consume tokens.
        
        Args:
            tokens: Number of tokens to consume
            
        Returns:
            True if tokens available, False otherwise
        """
        self.refill()
        
        if self.current_tokens >= tokens:
            self.current_tokens -= tokens
            return True
        return False
    
    def time_to_next_token(self) -> float:
        """Get seconds until next token is available."""
        if self.current_tokens >= 1.0:
            return 0.0
        
        self.refill()
        
        if self.current_tokens >= 1.0:
            return 0.0
        
        # Time to get 1 token
        return (1.0 - self.current_tokens) / self.max_tokens


class RateLimiter:
    """Rate limiter for LLM API calls using token bucket algorithm.
    
    Prevents exceeding provider rate limits with configurable per-provider
    limits. Handles rate limit errors with exponential backoff.
    
    Args:
        requests_per_second: Default global request rate (can be overridden per provider)
        exponential_backoff_base: Base multiplier for exponential backoff (default 2.0)
        max_backoff_seconds: Maximum backoff duration (default 60 seconds)
    """

    PROVIDER_DEFAULTS = {
        "gemini": 10,        # 10 requests/second
        "openai": 3,         # 3.5 requests/second (conservative)
        "llama": 5,          # 5 requests/second
        "databricks": 15,    # 15 requests/second
    }

    def __init__(
        self,
        requests_per_second: int = 10,
        exponential_backoff_base: float = 2.0,
        max_backoff_seconds: int = 60,
    ):
        """Initialize rate limiter."""
        self.default_rps = requests_per_second
        self.backoff_base = exponential_backoff_base
        self.max_backoff = max_backoff_seconds
        
        # Per-provider tokens
        self._tokens: dict[str, RateLimitToken] = {}
        self._lock = threading.RLock()
        
        logger.info(
            f"Initialized RateLimiter: {requests_per_second} req/s, "
            f"backoff={exponential_backoff_base}"
        )

    def wait_if_needed(self, provider: str = "gemini") -> None:
        """Wait until rate limit allows next request.
        
        Blocks until a token is available for the given provider.
        
        Args:
            provider: Provider name (e.g., "gemini-pro", "gpt-4")
        """
        with self._lock:
            token_bucket = self._get_or_create_bucket(provider)
            
            # Check if in backoff period
            now = time.time()
            if token_bucket.backoff_until > now:
                wait_time = token_bucket.backoff_until - now
                logger.warning(
                    f"Rate limit backoff for {provider}: waiting {wait_time:.1f}s"
                )
                time.sleep(wait_time)
                token_bucket.backoff_until = 0.0
            
            # Wait for token
            while not token_bucket.consume(1.0):
                wait_time = token_bucket.time_to_next_token()
                if wait_time > 0:
                    time.sleep(min(wait_time, 0.1))  # Sleep in 100ms chunks
            
            token_bucket.requests_made += 1
            logger.debug(
                f"Rate limit: {provider} "
                f"(requests={token_bucket.requests_made}, "
                f"hits={token_bucket.rate_limit_hits})"
            )

    def handle_rate_limit_error(
        self, provider: str, error_retry_after: Optional[float] = None
    ) -> float:
        """Handle a rate limit error from the provider.
        
        Updates backoff period with exponential backoff. If provider
        specifies retry_after, uses that instead.
        
        Args:
            provider: Provider name
            error_retry_after: Seconds to wait (from error response)
            
        Returns:
            Seconds to wait before retry
        """
        with self._lock:
            token_bucket = self._get_or_create_bucket(provider)
            token_bucket.rate_limit_hits += 1
            
            # Use provider's retry_after if available
            if error_retry_after:
                wait_time = min(error_retry_after, self.max_backoff)
                logger.warning(
                    f"Rate limit error from {provider}: "
                    f"waiting {wait_time:.1f}s (from error)"
                )
            else:
                # Exponential backoff: 2^hits * base, capped at max_backoff
                backoff = min(
                    (self.backoff_base ** token_bucket.rate_limit_hits),
                    self.max_backoff
                )
                wait_time = backoff
                logger.warning(
                    f"Rate limit error from {provider}: "
                    f"waiting {wait_time:.1f}s "
                    f"(attempt {token_bucket.rate_limit_hits})"
                )
            
            # Set backoff period
            token_bucket.backoff_until = time.time() + wait_time
            
            # Reduce rate limit for this provider (to avoid further errors)
            token_bucket.max_tokens = max(
                1.0,
                token_bucket.max_tokens * 0.5  # Reduce by half
            )
            
            return wait_time

    def set_provider_rate_limit(
        self, provider: str, requests_per_second: float
    ) -> None:
        """Set rate limit for a specific provider.
        
        Args:
            provider: Provider name
            requests_per_second: Maximum requests per second
        """
        with self._lock:
            token_bucket = self._get_or_create_bucket(provider)
            token_bucket.max_tokens = requests_per_second
            
            logger.info(
                f"Updated rate limit for {provider}: "
                f"{requests_per_second} req/s"
            )

    def get_stats(self) -> dict:
        """Get rate limiting statistics.
        
        Returns:
            Dictionary with per-provider statistics
        """
        with self._lock:
            stats = {}
            
            for provider, bucket in self._tokens.items():
                stats[provider] = {
                    'max_tokens': bucket.max_tokens,
                    'current_tokens': bucket.current_tokens,
                    'requests_made': bucket.requests_made,
                    'rate_limit_hits': bucket.rate_limit_hits,
                    'error_rate': (
                        bucket.rate_limit_hits / bucket.requests_made
                        if bucket.requests_made > 0 else 0.0
                    ),
                }
            
            return stats

    def reset_stats(self, provider: Optional[str] = None) -> None:
        """Reset statistics for provider(s).
        
        Args:
            provider: Specific provider to reset (None = all)
        """
        with self._lock:
            if provider:
                if provider in self._tokens:
                    self._tokens[provider].requests_made = 0
                    self._tokens[provider].rate_limit_hits = 0
            else:
                for bucket in self._tokens.values():
                    bucket.requests_made = 0
                    bucket.rate_limit_hits = 0
            
            logger.info(
                f"Reset rate limit stats for "
                f"{provider or 'all providers'}"
            )

    # --- Private helpers ---

    def _get_or_create_bucket(self, provider: str) -> RateLimitToken:
        """Get or create token bucket for provider.
        
        Args:
            provider: Provider name (can include model, e.g., "gemini-pro")
            
        Returns:
            RateLimitToken bucket
        """
        # Extract base provider name
        base_provider = provider.split('-')[0].lower()
        
        if provider not in self._tokens:
            # Get default rate limit for provider
            rps = self.PROVIDER_DEFAULTS.get(
                base_provider,
                self.default_rps
            )
            
            self._tokens[provider] = RateLimitToken(
                provider=provider,
                max_tokens=float(rps),
                current_tokens=float(rps),  # Start with full tokens
            )
        
        return self._tokens[provider]
