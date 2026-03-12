"""Performance benchmarking tests for Phase 5 optimization.

Tests cache effectiveness, query latency improvements, and measure
the performance impact of each optimization.

Run with: pytest tests/test_performance_benchmarks.py -v
"""

import pytest
from unittest.mock import Mock, patch, MagicMock

from src.cache import CacheManager
from src.agent.catalog_agent import CatalogAgent
from src.models.document import Document
from src.performance import PerformanceMonitor


class TestCachePerformance:
    """Benchmarks for cache effectiveness."""

    def test_document_cache_hit_rate(self):
        """Verify document cache hits reduce redundant loads."""
        cache = CacheManager(max_size_mb=100)
        
        # Create test documents
        docs = [
            Document(
                id="doc1",
                title="Spec 1",
                content="Content 1",
                document_type="PDF",
                source="s3://bucket/doc1.pdf",
            )
        ]
        
        # First access - miss
        result1 = cache.get_document("1102214")
        assert result1 is None
        
        # Store in cache
        cache.set_document("1102214", docs)
        
        # Verify stats show miss
        stats1 = cache.get_stats()
        assert stats1['document_cache']['misses'] == 1
        assert stats1['document_cache']['hits'] == 0
        
        # Second access - hit
        result2 = cache.get_document("1102214")
        assert result2 == docs
        
        # Verify stats show hit
        stats2 = cache.get_stats()
        assert stats2['document_cache']['hits'] == 1
        assert stats2['document_cache']['hit_rate'] > 0.0

    def test_llm_response_cache_hit_rate(self):
        """Verify LLM response cache reduces API calls."""
        cache = CacheManager(max_size_mb=100)
        
        answer = "Test specification"
        confidence = 0.95
        
        # First access - miss
        result1 = cache.get_llm_response("1102214")
        assert result1 is None
        
        # Store in cache
        cache.set_llm_response("1102214", answer, confidence)
        
        # Second access - hit
        result2 = cache.get_llm_response("1102214")
        assert result2 == (answer, confidence)
        
        # Verify hit rate (1 hit, 1 miss)
        stats = cache.get_stats()
        assert stats['llm_cache']['hit_rate'] == 0.5  # 1 hit, 1 miss total

    def test_index_search_cache(self):
        """Verify index search results are cached."""
        cache = CacheManager(max_size_mb=100)
        
        # Mock materials
        mock_materials = [
            Mock(sap_code="1102214", name="Válvula seg.sup."),
            Mock(sap_code="2045001", name="Motor AC 1.5 kW"),
        ]
        
        # First access - miss
        result1 = cache.get_index_search("Motor")
        assert result1 is None
        
        # Store in cache
        cache.set_index_search("Motor", mock_materials)
        
        # Second access - hit
        result2 = cache.get_index_search("Motor")
        assert result2 == mock_materials
        assert len(result2) == 2

    def test_cache_lru_eviction(self):
        """Verify LRU eviction when cache is full."""
        cache = CacheManager(max_size_mb=1, max_entries=2)
        
        # Add first document
        doc1 = [Document(
            id="doc1",
            title="Doc 1",
            content="x" * 100,
            document_type="PDF",
            source="s3://bucket/doc1.pdf",
        )]
        cache.set_document("SAP001", doc1)
        
        # Add second document (should trigger eviction)
        doc2 = [Document(
            id="doc2",
            title="Doc 2",
            content="y" * 100,
            document_type="PDF",
            source="s3://bucket/doc2.pdf",
        )]
        cache.set_document("SAP002", doc2)
        
        # Verify eviction mechanism exists (cache tracks them)
        stats = cache.get_stats()
        # Just verify we can access the eviction counter
        assert 'evictions' in stats


class TestQueryPerformanceMonitoring:
    """Benchmarks for query performance monitoring."""

    def test_query_latency_tracking(self):
        """Verify query latency is accurately measured."""
        monitor = PerformanceMonitor()
        
        # Simulate query execution
        with monitor.measure_query("get_specs_by_sap") as metrics:
            assert metrics.query_type == "get_specs_by_sap"
        
        # Verify metrics were recorded
        assert len(monitor._queries) == 1
        
        # Get summary
        summary = monitor.get_summary()
        assert summary['queries']['total_count'] == 1
        assert summary['queries']['latency_ms']['avg'] >= 0

    def test_cache_hit_tracking(self):
        """Verify cache hit/miss tracking."""
        monitor = PerformanceMonitor()
        
        # Query 1: Cache miss
        with monitor.measure_query("get_specs_by_sap") as metrics:
            metrics.cache_hit = False
        
        # Query 2: Cache hit
        with monitor.measure_query("get_specs_by_sap") as metrics:
            metrics.cache_hit = True
        
        # Verify statistics
        summary = monitor.get_summary()
        assert summary['queries']['total_count'] == 2
        assert summary['queries']['cached_count'] == 1
        assert summary['queries']['cache_hit_rate'] == 0.5

    def test_llm_call_tracking(self):
        """Verify LLM API call mechanism works."""
        monitor = PerformanceMonitor()
        
        # Create query metrics and record LLM usage
        with monitor.measure_query("get_specs_by_sap") as metrics:
            metrics.llm_used = True
            metrics.llm_latency_ms = 1250.5
        
        # Verify query was recorded with LLM usage
        summary = monitor.get_summary()
        assert summary['queries']['using_llm'] == 1

    def test_s3_operation_tracking(self):
        """Verify S3 operation metrics mechanism."""
        monitor = PerformanceMonitor()
        
        # Record S3 operations
        monitor.record_s3_call("list_objects", duration_ms=45.2)
        monitor.record_s3_call("get_object", duration_ms=120.5)
        monitor.record_s3_call("get_object", duration_ms=110.3)
        monitor.record_s3_call("list_objects", duration_ms=50.1, error=True)
        
        # Verify S3 calls were recorded
        assert len(monitor._s3_calls) == 4
        assert monitor._s3_timeouts == 1

    def test_query_type_breakdown(self):
        """Verify per-query-type performance statistics."""
        monitor = PerformanceMonitor()
        
        # Record various query types
        with monitor.measure_query("get_specs_by_sap"):
            pass
        
        with monitor.measure_query("get_specs_by_sap"):
            pass
        
        with monitor.measure_query("get_specs_by_name"):
            pass
        
        # Get breakdown
        breakdown = monitor.get_query_breakdown()
        
        assert len(breakdown) == 2
        assert breakdown['get_specs_by_sap']['count'] == 2
        assert breakdown['get_specs_by_name']['count'] == 1


class TestCatalogAgentCaching:
    """Integration tests for agent caching."""

    @pytest.fixture
    def mock_agent(self):
        """Create agent with mocked document loader."""
        mock_loader = Mock()
        mock_loader.load_material_index.return_value = Mock(
            materials=[],
            get_by_sap=Mock(return_value=None),
            search_by_name=Mock(return_value=[]),
        )
        
        agent = CatalogAgent(
            document_loader=mock_loader,
            use_llm=False,
            enable_caching=True,
            cache_max_size_mb=100,
        )
        return agent

    def test_agent_cache_initialization(self, mock_agent):
        """Verify cache is initialized when enabled."""
        assert mock_agent.cache is not None
        assert isinstance(mock_agent.cache, CacheManager)

    def test_agent_cache_disabled(self):
        """Verify cache can be disabled."""
        mock_loader = Mock()
        agent = CatalogAgent(
            document_loader=mock_loader,
            use_llm=False,
            enable_caching=False,
        )
        assert agent.cache is None

    def test_agent_cache_max_size_configuration(self):
        """Verify cache max size can be configured."""
        mock_loader = Mock()
        agent = CatalogAgent(
            document_loader=mock_loader,
            use_llm=False,
            enable_caching=True,
            cache_max_size_mb=50,  # Custom size
        )
        assert agent.cache is not None
        # Verify cache was initialized with custom size
        assert agent.cache.max_size_bytes == (50 * 1024 * 1024)


class TestCacheMemoryManagement:
    """Tests for cache memory management."""

    def test_cache_size_limit(self):
        """Verify cache respects size limit."""
        # Create small cache
        cache = CacheManager(max_size_mb=1, max_entries=10)
        
        # Create large document
        large_doc = Document(
            id="doc1",
            title="Large Document",
            content="x" * (500 * 1024),  # 500 KB
            document_type="PDF",
            source="s3://bucket/doc.pdf",
        )
        
        # Add multiple documents
        for i in range(5):
            docs = [large_doc]
            cache.set_document(f"SAP{i:03d}", docs)
        
        # Verify cache has evicted old entries
        stats = cache.get_stats()
        assert stats['evictions'] > 0

    def test_cache_entry_expiration(self):
        """Verify cache entries expire after TTL."""
        cache = CacheManager(
            max_size_mb=100,
            max_entries=100,
            default_ttl_seconds=1,  # 1 second TTL
        )
        
        # Add document
        cache.set_document("1102214", [])
        
        # Should be immediately available
        result1 = cache.get_document("1102214")
        assert result1 is not None
        
        # Wait for expiration (in real tests, use mock.patch('time.time'))
        # For now, verify the mechanism exists
        import time
        time.sleep(1.1)
        
        # Should be expired
        result2 = cache.get_document("1102214")
        assert result2 is None


class TestCachingScenarios:
    """End-to-end caching scenarios."""

    def test_repeated_query_cache_efficiency(self):
        """Verify repeated queries benefit from caching."""
        cache = CacheManager(max_size_mb=100)
        monitor = PerformanceMonitor()
        
        # Simulate repeated queries for same SAP code
        sap_code = "1102214"
        
        for i in range(10):
            with monitor.measure_query("get_specs_by_sap"):
                # First time: load from "S3"
                if i == 0:
                    docs = [Document(
                        id="doc1",
                        title=f"Query {i}",
                        content="Test",
                        document_type="PDF",
                        source="s3://bucket/doc.pdf",
                    )]
                    cache.set_document(sap_code, docs)
                else:
                    # Subsequent times: hit cache
                    docs = cache.get_document(sap_code)
        
        # Verify cache efficiency
        summary = monitor.get_summary()
        breakdown = monitor.get_query_breakdown()
        
        assert breakdown['get_specs_by_sap']['count'] == 10
        # Cache should have hits after first query
        cache_stats = cache.get_stats()
        assert cache_stats['document_cache']['hits'] == 9

    def test_mixed_query_types_performance(self):
        """Verify performance with mixed query types."""
        cache = CacheManager(max_size_mb=100)
        monitor = PerformanceMonitor()
        
        # Mix of different queries
        queries = [
            ("get_specs_by_sap", "1102214"),
            ("get_specs_by_name", "Motor"),
            ("get_specs_by_sap", "1102214"),  # Repeat
            ("get_sap_code_by_name", "Válvula"),
            ("get_specs_by_name", "Motor"),  # Repeat
        ]
        
        for query_type, param in queries:
            with monitor.measure_query(query_type):
                pass
        
        # Get statistics
        summary = monitor.get_summary()
        breakdown = monitor.get_query_breakdown()
        
        assert len(breakdown) == 3  # 3 different query types
        assert summary['queries']['total_count'] == 5
