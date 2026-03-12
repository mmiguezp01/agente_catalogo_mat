"""Performance monitoring module for Phase 5 optimization metrics.

Provides:
- Query-level latency tracking
- Cache efficiency monitoring
- LLM API usage statistics
- S3 operation metrics
- Summary statistics and reporting

Usage:
    from src.performance import PerformanceMonitor
    
    monitor = PerformanceMonitor()
    
    with monitor.measure_query("get_specs_by_sap"):
        result = agent.get_specifications_by_sap("1102214")
    
    monitor.print_summary()
"""

from .performance_monitor import PerformanceMonitor, QueryMetrics

__all__ = ["PerformanceMonitor", "QueryMetrics"]
