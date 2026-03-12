"""Optimized MaterialIndex with built-in caching for Phase 5.

Extends MaterialIndex with:
- Search result caching (LRU)
- SAP code lookup optimization
- Fuzzy match scoring caching
- Statistics tracking

Example:
    index = CachedMaterialIndex(materials)
    
    # First search - computed
    matches = index.search_by_name_cached("Motor")
    
    # Subsequent search - cached
    matches = index.search_by_name_cached("Motor")  # Instant hit
    
    # Get cache stats
    stats = index.get_cache_stats()
"""

import logging
from collections import OrderedDict
from typing import Optional

from ..fuzzy_matcher import FuzzyMaterialMatcher
from ..models.document import Material, MaterialIndex

logger = logging.getLogger(__name__)


class CachedMaterialIndex(MaterialIndex):
    """Extended MaterialIndex with built-in search result caching.
    
    Caches fuzzy match results and provides optimized lookups.
    Inherits from MaterialIndex to maintain compatibility.
    
    Args:
        materials: List of Material objects
        cache_size: Number of search results to cache (default 100)
    """

    def __init__(
        self,
        materials: list[Material],
        cache_size: int = 100,
    ):
        """Initialize cached material index."""
        super().__init__(materials)
        
        # Add fuzzy matcher for intelligent matching
        self._fuzzy_matcher = FuzzyMaterialMatcher()
        
        # Search result cache (query -> results)
        self._search_cache: OrderedDict[str, list[Material]] = OrderedDict()
        self.cache_size = cache_size
        
        # SAP code lookup (fast path)
        self._sap_lookup: dict[str, Material] = {}
        self._build_sap_lookup()
        
        # Cache statistics
        self._cache_hits = 0
        self._cache_misses = 0
        
        logger.info(
            f"Initialized CachedMaterialIndex with {len(materials)} "
            f"materials, cache_size={cache_size}"
        )

    def search_by_name_cached(self, name: str) -> list[Material]:
        """Search materials by name with result caching.
        
        Uses fuzzy matching and caches results for repeated queries.
        
        Args:
            name: Material name (full or partial)
            
        Returns:
            List of matching Material objects
        """
        # Check cache first
        name_lower = name.lower()
        if name_lower in self._search_cache:
            self._cache_hits += 1
            logger.debug(
                f"Search cache hit: '{name}' "
                f"({self._cache_hits} hits total)"
            )
            # Move to end (LRU)
            self._search_cache.move_to_end(name_lower)
            return self._search_cache[name_lower]
        
        # Cache miss - compute results
        self._cache_misses += 1
        
        # Use fuzzy matcher for better results
        matches = self._fuzzy_matcher.find_matches(
            name,
            [m.name for m in self.materials],
            threshold=0.6
        )
        
        # Convert names back to Material objects
        matched_materials = [
            m for m in self.materials
            if m.name in matches
        ]
        
        # Add to cache
        self._add_to_search_cache(name_lower, matched_materials)
        
        logger.debug(
            f"Search cache miss: '{name}' "
            f"({len(matched_materials)} results)"
        )
        
        return matched_materials

    def search_by_name_fast(self, name: str) -> list[Material]:
        """Fast search using prefix matching only (no fuzzy matching).
        
        Useful when you want quick approximate results without the
        computational cost of fuzzy matching.
        
        Args:
            name: Material name (full or partial)
            
        Returns:
            List of matching Material objects
        """
        name_lower = name.lower()
        return [
            m for m in self.materials
            if name_lower in m.name.lower()
        ]

    def get_by_sap_optimized(self, sap_code: str) -> Optional[Material]:
        """Get material by SAP code (O(1) lookup).
        
        Uses pre-built lookup table for instant access.
        
        Args:
            sap_code: SAP code
            
        Returns:
            Material object or None
        """
        return self._sap_lookup.get(sap_code)

    def get_cache_stats(self) -> dict:
        """Get cache statistics.
        
        Returns:
            Dictionary with cache performance metrics
        """
        total_queries = self._cache_hits + self._cache_misses
        hit_rate = (
            self._cache_hits / total_queries
            if total_queries > 0 else 0.0
        )
        
        return {
            'cache_hits': self._cache_hits,
            'cache_misses': self._cache_misses,
            'total_queries': total_queries,
            'hit_rate': hit_rate,
            'cached_entries': len(self._search_cache),
            'max_cache_size': self.cache_size,
        }

    def clear_search_cache(self) -> None:
        """Clear the search result cache."""
        self._search_cache.clear()
        logger.info("Search cache cleared")

    def reset_cache_stats(self) -> None:
        """Reset cache statistics counters."""
        self._cache_hits = 0
        self._cache_misses = 0
        logger.info("Cache statistics reset")

    # --- Private helpers ---

    def _build_sap_lookup(self) -> None:
        """Build SAP code -> Material lookup table.
        
        Called on initialization for O(1) SAP lookups.
        """
        for material in self.materials:
            self._sap_lookup[material.sap_code] = material
        
        logger.debug(
            f"Built SAP lookup table with {len(self._sap_lookup)} entries"
        )

    def _add_to_search_cache(self, query: str, results: list[Material]) -> None:
        """Add search results to cache with LRU eviction.
        
        Args:
            query: Search query (lowercase)
            results: List of matching materials
        """
        # Check if need to evict
        if len(self._search_cache) >= self.cache_size:
            # Remove oldest (first inserted)
            evicted_query, _ = self._search_cache.popitem(last=False)
            logger.debug(f"Evicted search cache entry: '{evicted_query}'")
        
        # Add new entry
        self._search_cache[query] = results
        self._search_cache.move_to_end(query)


class MaterialIndexFactory:
    """Factory for creating optimized MaterialIndex instances.
    
    Provides convenient methods for creating either cached or
    non-cached indexes depending on needs.
    """

    @staticmethod
    def create_cached(
        materials: list[Material],
        cache_size: int = 100,
    ) -> CachedMaterialIndex:
        """Create a cached material index.
        
        Args:
            materials: List of materials
            cache_size: Number of search results to cache
            
        Returns:
            CachedMaterialIndex instance
        """
        return CachedMaterialIndex(materials, cache_size=cache_size)

    @staticmethod
    def create_plain(
        materials: list[Material],
    ) -> MaterialIndex:
        """Create a standard material index without caching.
        
        Args:
            materials: List of materials
            
        Returns:
            MaterialIndex instance
        """
        return MaterialIndex(materials)
