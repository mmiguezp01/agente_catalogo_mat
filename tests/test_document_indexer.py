"""Tests for document indexer."""

import tempfile
from unittest.mock import MagicMock, patch

import pytest

from src.knowledge_base.document_indexer import DocumentIndexer
from src.models.document import Document, Material, MaterialIndex


class TestDocumentIndexer:
    """Tests for DocumentIndexer class."""

    @pytest.fixture
    def material_index(self):
        """Create test material index."""
        index = MaterialIndex()
        index.add_material(Material(sap_code="1102214", name="Valve"))
        index.add_material(Material(sap_code="2045001", name="Motor"))
        index.add_material(Material(sap_code="3001500", name="Bearing"))
        return index

    @pytest.fixture
    def mock_loader(self):
        """Create mock document loader."""
        loader = MagicMock()
        return loader

    def test_init(self, mock_loader, material_index):
        """Test DocumentIndexer initialization."""
        indexer = DocumentIndexer(mock_loader, material_index)
        
        assert indexer.document_loader == mock_loader
        assert indexer.material_index == material_index
        assert not indexer._built
        assert len(indexer._index) == 0

    def test_build_index_success(self, mock_loader, material_index):
        """Test successful index building."""
        # Mock documents for each material
        doc1 = Document(
            id="1102214_spec.pdf",
            title="spec.pdf",
            content="Valve specifications",
            source="s3://bucket/1102214 - Valve/spec.pdf",
            document_type="PDF",
            sap_code="1102214",
        )
        doc2 = Document(
            id="2045001_manual.docx",
            title="manual.docx",
            content="Motor manual",
            source="s3://bucket/2045001 - Motor/manual.docx",
            document_type="DOCX",
            sap_code="2045001",
        )
        
        # Setup mock to return documents for first two materials
        mock_loader.load_documents_for_material.side_effect = [
            [doc1],  # 1102214
            [doc2],  # 2045001
            [],      # 3001500 (no documents)
        ]
        
        indexer = DocumentIndexer(mock_loader, material_index)
        indexer.build_index()
        
        assert indexer._built
        assert indexer._indexed_count == 2  # Two materials have docs
        assert len(indexer._index) == 3  # All materials in index
        assert indexer.has_documents("1102214")
        assert indexer.has_documents("2045001")
        assert not indexer.has_documents("3001500")

    def test_get_documents_by_sap(self, mock_loader, material_index):
        """Test retrieving documents by SAP code."""
        doc = Document(
            id="1102214_spec.pdf",
            title="spec.pdf",
            content="Specifications",
            source="s3://bucket/1102214 - Valve/spec.pdf",
            document_type="PDF",
            sap_code="1102214",
        )
        
        mock_loader.load_documents_for_material.side_effect = [
            [doc],
            [],
            [],
        ]
        
        indexer = DocumentIndexer(mock_loader, material_index)
        indexer.build_index()
        
        # Test retrieval
        docs = indexer.get_documents_by_sap("1102214")
        assert len(docs) == 1
        assert docs[0].title == "spec.pdf"
        
        # Test empty
        docs_empty = indexer.get_documents_by_sap("3001500")
        assert len(docs_empty) == 0
        
        # Test non-existent (not in index)
        docs_missing = indexer.get_documents_by_sap("9999999")
        assert len(docs_missing) == 0

    def test_get_documents_not_built_error(self, mock_loader, material_index):
        """Test error when accessing documents before building index."""
        indexer = DocumentIndexer(mock_loader, material_index)
        
        with pytest.raises(RuntimeError, match="Index not built"):
            indexer.get_documents_by_sap("1102214")

    def test_build_index_no_materials_error(self, mock_loader):
        """Test error when no materials in index."""
        empty_index = MaterialIndex()
        indexer = DocumentIndexer(mock_loader, empty_index)
        
        with pytest.raises(RuntimeError, match="Material index not loaded"):
            indexer.build_index()

    def test_build_index_all_failed_error(self, mock_loader, material_index):
        """Test error when no materials can be indexed."""
        # All return empty lists
        mock_loader.load_documents_for_material.return_value = []
        
        indexer = DocumentIndexer(mock_loader, material_index)
        
        with pytest.raises(RuntimeError, match="Could not index any materials"):
            indexer.build_index()

    def test_index_stats(self, mock_loader, material_index):
        """Test index statistics."""
        doc = Document(
            id="1102214_spec.pdf",
            title="spec.pdf",
            content="Specifications",
            source="s3://bucket/1102214 - Valve/spec.pdf",
            document_type="PDF",
            sap_code="1102214",
        )
        
        mock_loader.load_documents_for_material.side_effect = [
            [doc],
            [],
            [],
        ]
        
        indexer = DocumentIndexer(mock_loader, material_index)
        indexer.build_index()
        
        stats = indexer.get_index_stats()
        
        assert stats["is_built"]
        assert stats["materials_total"] == 3
        assert stats["materials_with_docs"] == 1
        assert stats["materials_without_docs"] == 2
        assert stats["total_documents_indexed"] == 1

    def test_index_counts(self, mock_loader, material_index):
        """Test individual count methods."""
        doc1 = Document(
            id="1102214_spec.pdf",
            title="spec.pdf",
            content="Specifications",
            source="s3://bucket/1102214 - Valve/spec.pdf",
            document_type="PDF",
            sap_code="1102214",
        )
        doc2 = Document(
            id="2045001_manual.docx",
            title="manual.docx",
            content="Manual",
            source="s3://bucket/2045001 - Motor/manual.docx",
            document_type="DOCX",
            sap_code="2045001",
        )
        
        mock_loader.load_documents_for_material.side_effect = [
            [doc1],
            [doc2],
            [],
        ]
        
        indexer = DocumentIndexer(mock_loader, material_index)
        indexer.build_index()
        
        assert indexer.get_indexed_documents_count() == 2
        assert indexer.get_total_materials_count() == 3
        assert indexer.get_empty_materials_count() == 1

    def test_save_and_load_index(self, mock_loader, material_index):
        """Test persistence: save and load index."""
        doc = Document(
            id="1102214_spec.pdf",
            title="spec.pdf",
            content="Specifications",
            source="s3://bucket/1102214 - Valve/spec.pdf",
            document_type="PDF",
            sap_code="1102214",
        )
        
        mock_loader.load_documents_for_material.side_effect = [
            [doc],
            [],
            [],
        ]
        
        indexer = DocumentIndexer(mock_loader, material_index)
        indexer.build_index()
        
        # Save to temporary file
        with tempfile.NamedTemporaryFile(suffix=".pkl", delete=False) as tmp:
            tmp_path = tmp.name
        
        try:
            # Save
            indexer.save_index(tmp_path)
            
            # Create new indexer and load
            indexer2 = DocumentIndexer(mock_loader, material_index)
            loaded = indexer2.load_index(tmp_path)
            
            assert loaded
            assert indexer2._built
            assert indexer2.get_indexed_documents_count() == 1
            assert indexer2.has_documents("1102214")
            
            # Verify documents match
            docs = indexer2.get_documents_by_sap("1102214")
            assert len(docs) == 1
            assert docs[0].title == "spec.pdf"
            
        finally:
            # Cleanup
            import os
            if os.path.exists(tmp_path):
                os.remove(tmp_path)

    def test_load_nonexistent_file(self, mock_loader, material_index):
        """Test loading from non-existent file returns False."""
        indexer = DocumentIndexer(mock_loader, material_index)
        loaded = indexer.load_index("/nonexistent/path/index.pkl")
        
        assert not loaded
        assert not indexer._built

    def test_save_without_building_error(self, mock_loader, material_index):
        """Test error when saving without building index."""
        indexer = DocumentIndexer(mock_loader, material_index)
        
        with pytest.raises(RuntimeError, match="Index not built"):
            indexer.save_index("test.pkl")

    def test_has_documents_before_building(self, mock_loader, material_index):
        """Test has_documents returns False before building."""
        indexer = DocumentIndexer(mock_loader, material_index)
        
        assert not indexer.has_documents("1102214")

    def test_export_to_json(self, mock_loader, material_index):
        """Test exporting index metadata to JSON."""
        doc1 = Document(
            id="1102214_spec.pdf",
            title="spec.pdf",
            content="Specifications",
            source="s3://bucket/1102214 - Valve/spec.pdf",
            document_type="PDF",
            sap_code="1102214",
        )
        doc2 = Document(
            id="1102214_manual.docx",
            title="manual.docx",
            content="Manual",
            source="s3://bucket/1102214 - Valve/manual.docx",
            document_type="DOCX",
            sap_code="1102214",
        )
        
        mock_loader.load_documents_for_material.side_effect = [
            [doc1, doc2],
            [],
            [],
        ]
        
        indexer = DocumentIndexer(mock_loader, material_index)
        indexer.build_index()
        
        # Export to temporary file
        with tempfile.NamedTemporaryFile(
            suffix=".json", delete=False, mode="w"
        ) as tmp:
            tmp_path = tmp.name
        
        try:
            indexer.export_to_json(tmp_path)
            
            # Verify file exists and contains data
            import json
            with open(tmp_path) as f:
                data = json.load(f)
            
            assert "1102214" in data
            assert data["1102214"]["document_count"] == 2
            assert "spec.pdf" in data["1102214"]["file_names"]
            assert "manual.docx" in data["1102214"]["file_names"]
            
        finally:
            # Cleanup
            import os
            if os.path.exists(tmp_path):
                os.remove(tmp_path)

    def test_export_without_building_error(self, mock_loader, material_index):
        """Test error when exporting without building index."""
        indexer = DocumentIndexer(mock_loader, material_index)
        
        with pytest.raises(RuntimeError, match="Index not built"):
            indexer.export_to_json("test.json")

    def test_string_representation(self, mock_loader, material_index):
        """Test string representation of indexer."""
        doc = Document(
            id="1102214_spec.pdf",
            title="spec.pdf",
            content="Specifications",
            source="s3://bucket/1102214 - Valve/spec.pdf",
            document_type="PDF",
            sap_code="1102214",
        )
        
        mock_loader.load_documents_for_material.side_effect = [
            [doc],
            [],
            [],
        ]
        
        indexer = DocumentIndexer(mock_loader, material_index)
        indexer.build_index()
        
        str_repr = str(indexer)
        assert "DocumentIndexer" in str_repr
        assert "built=True" in str_repr
        assert "1/3" in str_repr  # 1 material with docs out of 3
