"""Document indexer for building and retrieving knowledge base from S3."""

import json
import logging
import pickle
from pathlib import Path
from typing import Optional

from ..document_loader.s3_loader import DocumentLoader
from ..models.document import Document, Material, MaterialIndex

logger = logging.getLogger(__name__)


class DocumentIndexer:
    """Index documents from S3 by SAP code for fast retrieval.
    
    Builds an in-memory knowledge base mapping SAP codes to documents,
    with text extraction from PDFs, DOCX, XLSX files. Supports persistence
    via pickle or JSON export.
    
    Args:
        document_loader: DocumentLoader instance (S3DocumentLoader)
        material_index: MaterialIndex with all materials
        
    Attributes:
        _index: dict[str, list[Document]] - SAP code -> documents
        _built: bool - whether index has been built
    """

    def __init__(
        self,
        document_loader: DocumentLoader,
        material_index: MaterialIndex,
    ):
        """Initialize document indexer."""
        self.document_loader = document_loader
        self.material_index = material_index
        self._index: dict[str, list[Document]] = {}
        self._built = False
        self._indexed_count = 0
        
        logger.info(
            "Initialized DocumentIndexer "
            f"({len(material_index)} materials)"
        )

    def build_index(self) -> None:
        """Build the knowledge base index from S3.
        
        Loads all documents for each material in the index,
        extracting text from PDFs, DOCX, XLSX, etc.
        
        Raises:
            RuntimeError: If document loading fails for all materials
        """
        logger.info("Building document index from S3...")
        
        if not self.material_index:
            raise RuntimeError("Material index not loaded")
        
        successful = 0
        failed = 0
        
        for material in self.material_index.materials:
            try:
                # Load documents for this material
                documents = (
                    self.document_loader.load_documents_for_material(
                        material.sap_code
                    )
                )
                
                if documents:
                    self._index[material.sap_code] = documents
                    successful += 1
                    logger.debug(
                        f"Indexed {material.sap_code}: "
                        f"{len(documents)} documents"
                    )
                else:
                    # Material exists but has no documents
                    self._index[material.sap_code] = []
                    logger.debug(f"No documents for {material.sap_code}")
                    
            except Exception as e:
                failed += 1
                logger.warning(
                    f"Failed to index {material.sap_code}: {e}"
                )
                self._index[material.sap_code] = []
        
        self._built = True
        self._indexed_count = successful
        
        logger.info(
            f"✓ Built index: {successful} materials with docs, "
            f"{failed} failed"
        )
        
        if successful == 0:
            raise RuntimeError(
                "Could not index any materials from S3"
            )

    def get_documents_by_sap(self, sap_code: str) -> list[Document]:
        """Retrieve indexed documents for a material.
        
        Args:
            sap_code: Material SAP code
            
        Returns:
            List of Document objects for this SAP code (empty if not found)
        """
        if not self._built:
            raise RuntimeError(
                "Index not built. Call build_index() first."
            )
        
        return self._index.get(sap_code, [])

    def get_indexed_documents_count(self) -> int:
        """Get number of materials with indexed documents.
        
        Returns:
            Count of materials that have documents
        """
        return self._indexed_count

    def get_total_materials_count(self) -> int:
        """Get total materials in index (with or without docs).
        
        Returns:
            Total count from material_index
        """
        return len(self.material_index)

    def get_empty_materials_count(self) -> int:
        """Get number of materials without documents.
        
        Returns:
            Count of materials with no documents
        """
        return self.get_total_materials_count() - self._indexed_count

    def has_documents(self, sap_code: str) -> bool:
        """Check if material has indexed documents.
        
        Args:
            sap_code: Material SAP code
            
        Returns:
            True if documents exist for this SAP code
        """
        if not self._built:
            return False
        
        return len(self._index.get(sap_code, [])) > 0

    def save_index(self, path: str) -> None:
        """Save index to disk for faster startup.
        
        Saves as pickle file containing:
        - _index: dict of SAP code -> documents
        - _indexed_count: stats
        
        Args:
            path: File path to save to (e.g., "./knowledge_base.pkl")
            
        Raises:
            RuntimeError: If index not built or save fails
        """
        if not self._built:
            raise RuntimeError("Index not built. Cannot save.")
        
        try:
            filepath = Path(path)
            
            # Save index data
            data = {
                "index": self._index,
                "indexed_count": self._indexed_count,
                "total_materials": self.get_total_materials_count(),
            }
            
            with open(filepath, "wb") as f:
                pickle.dump(data, f)
            
            logger.info(f"✓ Saved index to {path}")
            
        except Exception as e:
            logger.error(f"Failed to save index: {e}")
            raise RuntimeError(f"Failed to save index: {e}")

    def load_index(self, path: str) -> bool:
        """Load index from disk to avoid rebuilding.
        
        Note: Loaded index is read-only. For modifications, rebuild.
        
        Args:
            path: File path to load from
            
        Returns:
            True if successfully loaded, False if file not found
            
        Raises:
            RuntimeError: If loaded index is corrupted
        """
        filepath = Path(path)
        
        if not filepath.exists():
            logger.debug(f"Index file not found: {path}")
            return False
        
        try:
            with open(filepath, "rb") as f:
                data = pickle.load(f)
            
            self._index = data.get("index", {})
            self._indexed_count = data.get("indexed_count", 0)
            self._built = True
            
            logger.info(
                f"✓ Loaded index from {path} "
                f"({self._indexed_count} materials)"
            )
            return True
            
        except Exception as e:
            logger.error(f"Failed to load index: {e}")
            raise RuntimeError(f"Failed to load index: {e}")

    def export_to_json(self, path: str) -> None:
        """Export index metadata to JSON (for debugging/analysis).
        
        Exports mapping of SAP code -> document count and file names.
        
        Args:
            path: File path for JSON export
            
        Raises:
            RuntimeError: If index not built
        """
        if not self._built:
            raise RuntimeError("Index not built. Cannot export.")
        
        try:
            export_data = {}
            
            for sap_code, documents in self._index.items():
                export_data[sap_code] = {
                    "document_count": len(documents),
                    "file_names": [doc.title for doc in documents],
                    "file_types": list(set(doc.document_type for doc in documents)),
                }
            
            filepath = Path(path)
            with open(filepath, "w") as f:
                json.dump(export_data, f, indent=2)
            
            logger.info(f"✓ Exported index metadata to {path}")
            
        except Exception as e:
            logger.error(f"Failed to export index: {e}")
            raise RuntimeError(f"Failed to export index: {e}")

    def get_index_stats(self) -> dict:
        """Get statistics about the indexed knowledge base.
        
        Returns:
            Dictionary with:
            - is_built: bool
            - materials_total: int
            - materials_with_docs: int
            - materials_without_docs: int
            - total_documents_indexed: int
        """
        total_docs = sum(
            len(docs) for docs in self._index.values()
        )
        
        return {
            "is_built": self._built,
            "materials_total": self.get_total_materials_count(),
            "materials_with_docs": self._indexed_count,
            "materials_without_docs": self.get_empty_materials_count(),
            "total_documents_indexed": total_docs,
        }

    def __str__(self) -> str:
        """Return string representation."""
        stats = self.get_index_stats()
        return (
            f"DocumentIndexer("
            f"built={stats['is_built']}, "
            f"materials={stats['materials_with_docs']}/{stats['materials_total']}, "
            f"docs={stats['total_documents_indexed']})"
        )

    def __repr__(self) -> str:
        """Return detailed representation."""
        return str(self)
