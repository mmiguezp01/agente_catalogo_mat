"""Caching system for Phase 5 deployment optimization.

Multi-level caching with:
- Document cache (LRU eviction, configurable TTL)
- LLM response cache (time-based + LRU)
- Index search cache (query result caching)
- Thread-safe operations
- Comprehensive statistics

Usage:
    from src.cache import CacheManager
    
    cache = CacheManager(max_size_mb=100, max_entries=1000)
    
    # Document caching
    docs = cache.get_document("1102214")
    if docs is None:
        docs = load_documents("1102214")
        cache.set_document("1102214", docs)
    
    # LLM response caching
    llm_result = cache.get_llm_response("1102214")
    if llm_result is None:
        answer, confidence = llm_summarize(docs)
        cache.set_llm_response("1102214", answer, confidence)
    
    # Statistics
    stats = cache.get_stats()
    print(f"LLM cache hit rate: {stats['llm_cache']['hit_rate']:.2%}")
"""

from .cache_manager import CacheManager, CacheEntry

__all__ = ["CacheManager", "CacheEntry"]
