"""Cache management system for documents and LLM responses.

Implements a multi-level caching strategy:
1. Document Cache: Caches parsed documents by SAP code (LRU eviction)
2. LLM Response Cache: Caches LLM summarization results (time-based + LRU)
3. Index Cache: Caches material index searches

Uses LRU (Least Recently Used) eviction for memory efficiency.
Thread-safe for concurrent requests.
"""

import logging
import threading
import time
from collections import OrderedDict
from dataclasses import dataclass, field
from typing import Any, Optional

logger = logging.getLogger(__name__)


@dataclass
class CacheEntry:
    """Single cache entry with metadata."""
    key: str
    value: Any
    created_at: float = field(default_factory=time.time)
    accessed_at: float = field(default_factory=time.time)
    access_count: int = 0
    size_bytes: int = 0
    
    def update_access(self) -> None:
        """Update access metadata."""
        self.accessed_at = time.time()
        self.access_count += 1
    
    def is_expired(self, ttl_seconds: Optional[int]) -> bool:
        """Check if entry has expired based on TTL.
        
        Args:
            ttl_seconds: Time-to-live in seconds (None = no expiration)
            
        Returns:
            True if expired, False otherwise
        """
        if ttl_seconds is None:
            return False
        return (time.time() - self.created_at) > ttl_seconds


class CacheManager:
    """Multi-level cache with LRU eviction and TTL support.
    
    Features:
    - LRU eviction when max size/count reached
    - Per-cache TTL (time-to-live) configuration
    - Hit/miss statistics
    - Thread-safe operations
    - Optional persistence (pickle/JSON)
    
    Args:
        max_size_mb: Maximum cache size in MB (default 100MB)
        max_entries: Maximum number of entries (default 1000)
        default_ttl_seconds: Default TTL for all caches (None = infinite)
    """

    def __init__(
        self,
        max_size_mb: int = 100,
        max_entries: int = 1000,
        default_ttl_seconds: Optional[int] = None,
    ):
        """Initialize cache manager."""
        self.max_size_bytes = max_size_mb * 1024 * 1024
        self.max_entries = max_entries
        self.default_ttl_seconds = default_ttl_seconds
        
        # Separate caches for different data types
        self._document_cache: OrderedDict[str, CacheEntry] = OrderedDict()
        self._llm_response_cache: OrderedDict[str, CacheEntry] = OrderedDict()
        self._index_search_cache: OrderedDict[str, CacheEntry] = OrderedDict()
        
        # Statistics
        self._stats = {
            "document_hits": 0,
            "document_misses": 0,
            "llm_hits": 0,
            "llm_misses": 0,
            "index_hits": 0,
            "index_misses": 0,
            "evictions": 0,
        }
        
        # Thread safety
        self._lock = threading.RLock()
        
        logger.info(
            f"Initialized CacheManager: "
            f"max_size={max_size_mb}MB, "
            f"max_entries={max_entries}, "
            f"ttl={default_ttl_seconds}s"
        )

    # --- Document Cache ---

    def get_document(self, sap_code: str) -> Optional[Any]:
        """Retrieve cached document(s) for a SAP code.
        
        Args:
            sap_code: Material SAP code
            
        Returns:
            Cached document list or None if not found/expired
        """
        with self._lock:
            key = f"doc:{sap_code}"
            
            if key not in self._document_cache:
                self._stats["document_misses"] += 1
                return None
            
            entry = self._document_cache[key]
            
            # Check expiration
            if entry.is_expired(self.default_ttl_seconds):
                logger.debug(f"Document cache expired: {key}")
                del self._document_cache[key]
                self._stats["document_misses"] += 1
                return None
            
            # Move to end (LRU) and update access
            self._document_cache.move_to_end(key)
            entry.update_access()
            self._stats["document_hits"] += 1
            
            logger.debug(
                f"Document cache hit: {key} "
                f"(access #{entry.access_count})"
            )
            return entry.value

    def set_document(self, sap_code: str, documents: list) -> None:
        """Cache document(s) for a SAP code.
        
        Args:
            sap_code: Material SAP code
            documents: List of Document objects
        """
        with self._lock:
            key = f"doc:{sap_code}"
            
            # Calculate size (rough estimate)
            size_bytes = sum(
                len(str(d.__dict__).encode('utf-8')) 
                for d in documents
            )
            
            # Check if we need to evict
            self._maybe_evict_document_cache(size_bytes)
            
            # Store entry
            entry = CacheEntry(
                key=key,
                value=documents,
                size_bytes=size_bytes,
            )
            
            self._document_cache[key] = entry
            self._document_cache.move_to_end(key)
            
            logger.debug(
                f"Cached {len(documents)} documents for {key} "
                f"({size_bytes} bytes)"
            )

    # --- LLM Response Cache ---

    def get_llm_response(
        self, sap_code: str, cache_key: Optional[str] = None
    ) -> Optional[tuple[str, float]]:
        """Retrieve cached LLM response.
        
        Args:
            sap_code: Material SAP code
            cache_key: Optional custom cache key (default: sap_code)
            
        Returns:
            Tuple of (answer, confidence) or None if not cached/expired
        """
        with self._lock:
            key = cache_key or f"llm:{sap_code}"
            
            if key not in self._llm_response_cache:
                self._stats["llm_misses"] += 1
                return None
            
            entry = self._llm_response_cache[key]
            
            # LLM cache TTL: 24 hours by default
            llm_ttl = self.default_ttl_seconds or (24 * 3600)
            if entry.is_expired(llm_ttl):
                logger.debug(f"LLM response cache expired: {key}")
                del self._llm_response_cache[key]
                self._stats["llm_misses"] += 1
                return None
            
            # Move to end (LRU) and update access
            self._llm_response_cache.move_to_end(key)
            entry.update_access()
            self._stats["llm_hits"] += 1
            
            logger.debug(
                f"LLM cache hit: {key} "
                f"(access #{entry.access_count})"
            )
            return entry.value

    def set_llm_response(
        self,
        sap_code: str,
        answer: str,
        confidence: float,
        cache_key: Optional[str] = None,
    ) -> None:
        """Cache LLM response.
        
        Args:
            sap_code: Material SAP code
            answer: LLM-generated answer
            confidence: Confidence score (0.0-1.0)
            cache_key: Optional custom cache key
        """
        with self._lock:
            key = cache_key or f"llm:{sap_code}"
            
            # Calculate size
            size_bytes = len(answer.encode('utf-8')) + 16  # + float overhead
            
            # Check eviction
            self._maybe_evict_llm_cache(size_bytes)
            
            # Store entry
            response_tuple = (answer, confidence)
            entry = CacheEntry(
                key=key,
                value=response_tuple,
                size_bytes=size_bytes,
            )
            
            self._llm_response_cache[key] = entry
            self._llm_response_cache.move_to_end(key)
            
            logger.debug(
                f"Cached LLM response for {key} "
                f"({size_bytes} bytes, confidence={confidence})"
            )

    # --- Index Search Cache ---

    def get_index_search(self, query: str) -> Optional[list]:
        """Retrieve cached material index search results.
        
        Args:
            query: Search query string
            
        Returns:
            List of matching materials or None if not cached
        """
        with self._lock:
            key = f"idx:{query.lower()}"
            
            if key not in self._index_search_cache:
                self._stats["index_misses"] += 1
                return None
            
            entry = self._index_search_cache[key]
            
            # Index cache TTL: 1 hour
            idx_ttl = 3600
            if entry.is_expired(idx_ttl):
                logger.debug(f"Index search cache expired: {key}")
                del self._index_search_cache[key]
                self._stats["index_misses"] += 1
                return None
            
            # Move to end (LRU) and update access
            self._index_search_cache.move_to_end(key)
            entry.update_access()
            self._stats["index_hits"] += 1
            
            logger.debug(
                f"Index cache hit: {key} "
                f"(results={len(entry.value)})"
            )
            return entry.value

    def set_index_search(self, query: str, results: list) -> None:
        """Cache material index search results.
        
        Args:
            query: Search query string
            results: List of matching materials
        """
        with self._lock:
            key = f"idx:{query.lower()}"
            
            # Calculate size
            size_bytes = sum(
                len(str(r.__dict__).encode('utf-8')) 
                for r in results if hasattr(r, '__dict__')
            )
            
            # Check eviction
            self._maybe_evict_index_cache(size_bytes)
            
            # Store entry
            entry = CacheEntry(
                key=key,
                value=results,
                size_bytes=size_bytes,
            )
            
            self._index_search_cache[key] = entry
            self._index_search_cache.move_to_end(key)
            
            logger.debug(
                f"Cached index search for {key} "
                f"({len(results)} results, {size_bytes} bytes)"
            )

    # --- Statistics & Monitoring ---

    def get_stats(self) -> dict:
        """Get cache statistics.
        
        Returns:
            Dictionary with hit/miss rates and cache sizes
        """
        with self._lock:
            doc_total = self._stats["document_hits"] + \
                        self._stats["document_misses"]
            llm_total = self._stats["llm_hits"] + \
                        self._stats["llm_misses"]
            idx_total = self._stats["index_hits"] + \
                        self._stats["index_misses"]
            
            return {
                "document_cache": {
                    "entries": len(self._document_cache),
                    "hits": self._stats["document_hits"],
                    "misses": self._stats["document_misses"],
                    "hit_rate": (self._stats["document_hits"] / doc_total 
                                if doc_total > 0 else 0.0),
                },
                "llm_cache": {
                    "entries": len(self._llm_response_cache),
                    "hits": self._stats["llm_hits"],
                    "misses": self._stats["llm_misses"],
                    "hit_rate": (self._stats["llm_hits"] / llm_total 
                                if llm_total > 0 else 0.0),
                },
                "index_cache": {
                    "entries": len(self._index_search_cache),
                    "hits": self._stats["index_hits"],
                    "misses": self._stats["index_misses"],
                    "hit_rate": (self._stats["index_hits"] / idx_total 
                                if idx_total > 0 else 0.0),
                },
                "evictions": self._stats["evictions"],
            }

    def clear_all(self) -> None:
        """Clear all caches."""
        with self._lock:
            self._document_cache.clear()
            self._llm_response_cache.clear()
            self._index_search_cache.clear()
            logger.info("All caches cleared")

    # --- Private: LRU Eviction ---

    def _maybe_evict_document_cache(self, incoming_size: int) -> None:
        """Evict least recently used entries if needed.
        
        Args:
            incoming_size: Size of data being added
        """
        target_size = self.max_size_bytes - incoming_size
        current_size = sum(e.size_bytes 
                          for e in self._document_cache.values())
        
        while (current_size > target_size and 
               len(self._document_cache) > 0):
            # Remove oldest (first inserted)
            key, entry = self._document_cache.popitem(last=False)
            current_size -= entry.size_bytes
            self._stats["evictions"] += 1
            logger.debug(f"Evicted document cache entry: {key}")

    def _maybe_evict_llm_cache(self, incoming_size: int) -> None:
        """Evict LRU entries from LLM response cache if needed."""
        if len(self._llm_response_cache) >= self.max_entries:
            # Remove oldest
            try:
                key, entry = self._llm_response_cache.popitem(last=False)
                self._stats["evictions"] += 1
                logger.debug(f"Evicted LLM cache entry: {key}")
            except KeyError:
                pass

    def _maybe_evict_index_cache(self, incoming_size: int) -> None:
        """Evict LRU entries from index search cache if needed."""
        if len(self._index_search_cache) >= self.max_entries // 10:
            # Remove oldest
            try:
                key, entry = self._index_search_cache.popitem(last=False)
                self._stats["evictions"] += 1
                logger.debug(f"Evicted index cache entry: {key}")
            except KeyError:
                pass
