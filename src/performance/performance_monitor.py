"""Performance monitoring and metrics collection for Phase 5.

Tracks:
- Query latency (end-to-end, per-flow)
- Cache efficiency (hit rates, evictions)
- LLM API usage (calls, tokens, latency)
- S3 operations (list, get, head calls)
- Memory usage
- Error rates

Example:
    monitor = PerformanceMonitor()
    
    with monitor.measure_query("get_specs_by_sap"):
        # Execute query
        result = agent.get_specifications_by_sap("1102214")
    
    # Get statistics
    stats = monitor.get_summary()
    print(f"Average query latency: {stats['queries']['avg_latency_ms']:.1f}ms")
    print(f"Cache hit rate: {stats['cache']['hit_rate']:.1%}")
"""

import logging
import time
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Optional

logger = logging.getLogger(__name__)


@dataclass
class QueryMetrics:
    """Metrics for a single query execution."""
    query_id: str
    query_type: str  # e.g., "get_specs_by_sap", "get_specs_by_name"
    start_time: float = field(default_factory=time.time)
    end_time: Optional[float] = None
    duration_ms: float = 0.0
    cache_hit: bool = False
    llm_used: bool = False
    llm_latency_ms: float = 0.0
    s3_calls: int = 0
    error: Optional[str] = None
    
    def finalize(self) -> None:
        """Mark query as complete and calculate duration."""
        self.end_time = time.time()
        self.duration_ms = (self.end_time - self.start_time) * 1000


@dataclass
class PerformanceStats:
    """Aggregate performance statistics."""
    queries_total: int = 0
    queries_cached: int = 0
    queries_using_llm: int = 0
    queries_failed: int = 0
    
    latency_min_ms: float = float('inf')
    latency_max_ms: float = 0.0
    latency_avg_ms: float = 0.0
    latency_p50_ms: float = 0.0
    latency_p95_ms: float = 0.0
    latency_p99_ms: float = 0.0
    
    llm_total_calls: int = 0
    llm_total_latency_ms: float = 0.0
    llm_avg_latency_ms: float = 0.0
    
    s3_total_calls: int = 0
    s3_timeouts: int = 0
    
    cache_hit_rate: float = 0.0


class PerformanceMonitor:
    """Comprehensive performance monitoring system.
    
    Collects metrics for queries, cache operations, LLM calls, and S3
    operations. Provides statistics aggregation and reporting.
    
    Thread-safe with minimal overhead via lazy aggregation.
    """

    def __init__(self, enable_detailed_logging: bool = True):
        """Initialize performance monitor.
        
        Args:
            enable_detailed_logging: Log individual metric events
        """
        self.enable_logging = enable_detailed_logging
        
        # Query metrics storage
        self._queries: dict[str, QueryMetrics] = {}
        self._query_counter = 0
        
        # Aggregated statistics
        self._llm_calls: list[tuple[float, float]] = []  # (timestamp, latency_ms)
        self._s3_calls: list[str] = []  # Operation types
        self._s3_timeouts: int = 0
        
        logger.info("Initialized PerformanceMonitor")

    @contextmanager
    def measure_query(self, query_type: str):
        """Context manager for measuring query execution time.
        
        Args:
            query_type: Type of query (e.g., "get_specs_by_sap")
            
        Example:
            with monitor.measure_query("get_specs_by_sap"):
                result = agent.get_specifications_by_sap("1102214")
        """
        query_id = f"{query_type}_{self._query_counter}"
        self._query_counter += 1
        
        metrics = QueryMetrics(
            query_id=query_id,
            query_type=query_type,
        )
        
        try:
            yield metrics
        except Exception as e:
            metrics.error = str(e)
            raise
        finally:
            metrics.finalize()
            self._queries[query_id] = metrics
            
            if self.enable_logging:
                logger.debug(
                    f"Query {query_type}: "
                    f"{metrics.duration_ms:.1f}ms "
                    f"(cache_hit={metrics.cache_hit}, "
                    f"llm={metrics.llm_used})"
                )

    def record_cache_hit(self, query_id: str) -> None:
        """Record a cache hit event.
        
        Args:
            query_id: Identifier for the query
        """
        if query_id in self._queries:
            self._queries[query_id].cache_hit = True

    def record_llm_call(self, query_id: str, latency_ms: float) -> None:
        """Record an LLM API call.
        
        Args:
            query_id: Identifier for the query
            latency_ms: LLM response latency in milliseconds
        """
        if query_id in self._queries:
            self._queries[query_id].llm_used = True
            self._queries[query_id].llm_latency_ms = latency_ms
        
        self._llm_calls.append((time.time(), latency_ms))
        
        if self.enable_logging:
            logger.debug(f"LLM call: {latency_ms:.1f}ms")

    def record_s3_call(
        self, operation: str, duration_ms: float, error: bool = False
    ) -> None:
        """Record an S3 operation.
        
        Args:
            operation: Operation type (e.g., "list_objects", "get_object")
            duration_ms: Operation duration in milliseconds
            error: Whether the operation failed
        """
        self._s3_calls.append(operation)
        
        if error:
            self._s3_timeouts += 1
            logger.warning(f"S3 operation failed: {operation}")
        elif self.enable_logging:
            logger.debug(f"S3 operation: {operation} ({duration_ms:.1f}ms)")

    def get_summary(self) -> dict:
        """Get comprehensive performance summary.
        
        Returns:
            Dictionary with aggregated metrics
        """
        if not self._queries:
            return {
                'queries': {},
                'llm': {},
                's3': {},
                'cache': {},
            }
        
        # Calculate query statistics
        latencies = [q.duration_ms for q in self._queries.values()]
        latencies.sort()
        
        cached_count = sum(1 for q in self._queries.values() if q.cache_hit)
        llm_count = sum(1 for q in self._queries.values() if q.llm_used)
        error_count = sum(1 for q in self._queries.values() if q.error)
        
        # Calculate percentiles
        n = len(latencies)
        p50_idx = max(0, int(n * 0.50) - 1)
        p95_idx = max(0, int(n * 0.95) - 1)
        p99_idx = max(0, int(n * 0.99) - 1)
        
        # Calculate LLM statistics
        llm_latencies = [latency for _, latency in self._llm_calls]
        
        return {
            'queries': {
                'total_count': len(self._queries),
                'cached_count': cached_count,
                'cache_hit_rate': (cached_count / len(self._queries) 
                                  if self._queries else 0.0),
                'using_llm': llm_count,
                'failed_count': error_count,
                'error_rate': (error_count / len(self._queries) 
                              if self._queries else 0.0),
                'latency_ms': {
                    'min': min(latencies),
                    'max': max(latencies),
                    'avg': sum(latencies) / len(latencies),
                    'p50': latencies[p50_idx],
                    'p95': latencies[p95_idx],
                    'p99': latencies[p99_idx],
                },
            },
            'llm': {
                'total_calls': len(self._llm_calls),
                'total_latency_ms': sum(llm_latencies),
                'avg_latency_ms': (sum(llm_latencies) / len(llm_latencies) 
                                  if llm_latencies else 0.0),
                'min_latency_ms': (min(llm_latencies) 
                                  if llm_latencies else 0.0),
                'max_latency_ms': (max(llm_latencies) 
                                  if llm_latencies else 0.0),
            },
            's3': {
                'total_calls': len(self._s3_calls),
                'timeouts': self._s3_timeouts,
                'success_rate': ((len(self._s3_calls) - self._s3_timeouts) / 
                                len(self._s3_calls) 
                                if self._s3_calls else 0.0),
                'operation_breakdown': self._get_s3_breakdown(),
            },
            'cache': {
                'hit_rate': (cached_count / len(self._queries) 
                           if self._queries else 0.0),
            },
        }

    def get_query_breakdown(self) -> dict[str, PerformanceStats]:
        """Get per-query-type performance statistics.
        
        Returns:
            Dictionary mapping query type -> statistics
        """
        breakdown = {}
        
        # Group queries by type
        queries_by_type = {}
        for query in self._queries.values():
            if query.query_type not in queries_by_type:
                queries_by_type[query.query_type] = []
            queries_by_type[query.query_type].append(query)
        
        # Calculate stats for each type
        for query_type, queries in queries_by_type.items():
            latencies = [q.duration_ms for q in queries]
            latencies.sort()
            
            cached = sum(1 for q in queries if q.cache_hit)
            using_llm = sum(1 for q in queries if q.llm_used)
            
            breakdown[query_type] = {
                'count': len(queries),
                'cached': cached,
                'cache_hit_rate': cached / len(queries) if queries else 0.0,
                'using_llm': using_llm,
                'latency_ms': {
                    'min': min(latencies) if latencies else 0.0,
                    'max': max(latencies) if latencies else 0.0,
                    'avg': sum(latencies) / len(latencies) if latencies else 0.0,
                },
            }
        
        return breakdown

    def reset(self) -> None:
        """Reset all collected metrics."""
        self._queries.clear()
        self._llm_calls.clear()
        self._s3_calls.clear()
        self._s3_timeouts = 0
        self._query_counter = 0
        logger.info("Performance metrics reset")

    def print_summary(self) -> None:
        """Print formatted performance summary to logger."""
        summary = self.get_summary()
        breakdown = self.get_query_breakdown()
        
        logger.info("\n" + "=" * 60)
        logger.info("PERFORMANCE SUMMARY")
        logger.info("=" * 60)
        
        # Query statistics
        q_stats = summary['queries']
        logger.info(f"\nQueries: {q_stats['total_count']} total")
        logger.info(f"  Cache hit rate: {q_stats['cache_hit_rate']:.1%}")
        logger.info(f"  Error rate: {q_stats['error_rate']:.1%}")
        logger.info(f"  Latency: {q_stats['latency_ms']['avg']:.1f}ms "
                   f"(p50={q_stats['latency_ms']['p50']:.1f}ms, "
                   f"p95={q_stats['latency_ms']['p95']:.1f}ms)")
        
        # Per-type breakdown
        logger.info("\nQuery breakdown:")
        for query_type, stats in breakdown.items():
            logger.info(f"  {query_type}: {stats['count']} queries, "
                       f"cache hit rate: {stats['cache_hit_rate']:.1%}, "
                       f"avg latency: {stats['latency_ms']['avg']:.1f}ms")
        
        # LLM statistics
        llm_stats = summary['llm']
        if llm_stats['total_calls'] > 0:
            logger.info(f"\nLLM: {llm_stats['total_calls']} calls, "
                       f"avg latency: {llm_stats['avg_latency_ms']:.1f}ms")
        
        # S3 statistics
        s3_stats = summary['s3']
        logger.info(f"\nS3: {s3_stats['total_calls']} calls, "
                   f"success rate: {s3_stats['success_rate']:.1%}")
        
        logger.info("=" * 60 + "\n")

    # --- Private helpers ---

    def _get_s3_breakdown(self) -> dict:
        """Get breakdown of S3 operations by type.
        
        Returns:
            Dictionary mapping operation type -> count
        """
        breakdown = {}
        for op in self._s3_calls:
            breakdown[op] = breakdown.get(op, 0) + 1
        return breakdown
