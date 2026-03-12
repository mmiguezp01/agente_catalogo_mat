"""Data models for documents and configurations."""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional


@dataclass
class Material:
    """Represents a material/product from the catalog.
    
    Attributes:
        sap_code: Unique SAP material identifier (e.g., "1102214")
        name: Full material name
        category: Material category (optional)
        supplier: Supplier name (optional)
        metadata: Additional metadata from index
    """

    sap_code: str
    name: str
    category: Optional[str] = None
    supplier: Optional[str] = None
    metadata: dict = field(default_factory=dict)

    def __repr__(self) -> str:
        """Return string representation of material."""
        return f"Material(sap={self.sap_code}, name={self.name[:30]}...)"


@dataclass
class MaterialIndex:
    """Index of all materials from TablaMateriales.xlsx.
    
    Attributes:
        materials: List of Material objects
        sap_to_name: Mapping from SAP code to material name
        name_to_sap: Mapping from material name to SAP codes (may be multiple)
    """

    materials: list[Material] = field(default_factory=list)
    sap_to_name: dict = field(default_factory=dict)
    name_to_sap: dict = field(default_factory=dict)

    def add_material(self, material: Material) -> None:
        """Add a material to the index.
        
        Args:
            material: Material object to add
        """
        self.materials.append(material)
        self.sap_to_name[material.sap_code] = material.name
        
        # Support fuzzy matching with multiple variants of names
        name_lower = material.name.lower()
        if name_lower not in self.name_to_sap:
            self.name_to_sap[name_lower] = []
        self.name_to_sap[name_lower].append(material.sap_code)

    def get_by_sap(self, sap_code: str) -> Optional[Material]:
        """Get material by SAP code.
        
        Args:
            sap_code: SAP code to look up
            
        Returns:
            Material object or None if not found
        """
        for material in self.materials:
            if material.sap_code == sap_code:
                return material
        return None

    def search_by_name(self, name: str) -> list[Material]:
        """Search materials by name (case-insensitive, partial match).
        
        Args:
            name: Material name (full or partial)
            
        Returns:
            List of matching Material objects
        """
        name_lower = name.lower()
        matches = []
        
        for material in self.materials:
            if name_lower in material.name.lower():
                matches.append(material)
        
        return matches

    def __len__(self) -> int:
        """Return total number of materials in index."""
        return len(self.materials)


@dataclass
class Document:
    """Represents a document from the material catalog.
    
    Attributes:
        id: Unique identifier (S3 key)
        title: Document title
        content: Full text content of the document
        source: S3 path or source identifier
        document_type: Type of document (PDF, TXT, DOCX, XLSX, JPEG)
        sap_code: Associated SAP code (optional)
        metadata: Additional metadata (category, version, etc.)
        created_at: Document creation timestamp
        last_updated: Last update timestamp
    """

    id: str
    title: str
    content: str
    source: str
    document_type: str
    sap_code: Optional[str] = None
    metadata: dict = field(default_factory=dict)
    created_at: datetime = field(default_factory=datetime.utcnow)
    last_updated: datetime = field(default_factory=datetime.utcnow)

    def __repr__(self) -> str:
        """Return string representation of document."""
        return (
            f"Document(id={self.id}, title={self.title[:30]}, "
            f"type={self.document_type}, sap={self.sap_code})"
        )


@dataclass
class MaterialImage:
    """Represents an image associated with a material.
    
    Attributes:
        filename: Original filename
        s3_url: Full S3 URL to the image
        sap_code: Associated SAP code
        content_type: MIME type (e.g., "image/jpeg")
        size_bytes: File size in bytes (optional)
        metadata: Additional metadata (dimensions, etc.)
    """

    filename: str
    s3_url: str
    sap_code: str
    content_type: str = "image/jpeg"
    size_bytes: Optional[int] = None
    metadata: dict = field(default_factory=dict)

    def __repr__(self) -> str:
        """Return string representation of image."""
        return f"MaterialImage(file={self.filename}, sap={self.sap_code})"


@dataclass
class FileMetadata:
    """Detailed metadata for a single file in a material folder.
    
    Attributes:
        file_name: Original filename
        file_type: File type/extension (PDF, DOCX, XLSX, JPEG, etc.)
        file_path: Full S3 or SharePoint path
        file_url: Direct download/access URL
        file_size_bytes: File size in bytes
        content_type: MIME type (e.g., "application/pdf")
        last_modified: Last modification datetime
        category: File category (document, image, spreadsheet)
        description: Optional description
    """

    file_name: str
    file_type: str
    file_path: str
    file_url: str
    file_size_bytes: int
    content_type: str
    last_modified: Optional[datetime] = None
    category: str = "document"
    description: str = ""

    def __repr__(self) -> str:
        """Return string representation of file metadata."""
        return f"FileMetadata(name={self.file_name}, type={self.file_type})"


@dataclass
class MaterialFolderInfo:
    """Complete information about a material's folder and contents.
    
    Attributes:
        sap_code: Material SAP code
        material_name: Full material name
        folder_path: Full path to the material folder (S3/SharePoint)
        folder_url: Direct folder access URL
        documents: List of document files (PDF, DOCX, XLSX)
        images: List of image files (JPEG, PNG, etc.)
        total_files: Total file count
        folder_size_bytes: Total folder size in bytes
    """

    sap_code: str
    material_name: str
    folder_path: str
    folder_url: str
    documents: list[FileMetadata] = field(default_factory=list)
    images: list[FileMetadata] = field(default_factory=list)
    total_files: int = 0
    folder_size_bytes: int = 0

    def __repr__(self) -> str:
        """Return string representation of folder info."""
        return (
            f"MaterialFolderInfo(sap={self.sap_code}, "
            f"name={self.material_name}, files={self.total_files})"
        )


@dataclass
class QueryResult:
    """Result from the agent's query processing.
    
    Attributes:
        query: Original user query
        answer: Generated answer from the agent
        sap_code: Associated SAP code (if applicable)
        source_documents: List of document IDs used to generate the answer
        source_images: List of image URLs used
        confidence: Confidence score of the answer (0.0 to 1.0)
        tokens_used: Number of tokens used in the LLM call
        error: Error message if query failed
    """

    query: str
    answer: str
    sap_code: Optional[str] = None
    source_documents: list[str] = field(default_factory=list)
    source_images: list[str] = field(default_factory=list)
    confidence: float = 0.0
    tokens_used: int = 0
    error: Optional[str] = None

    def __repr__(self) -> str:
        """Return string representation of query result."""
        return (
            f"QueryResult(query={self.query[:40]}..., "
            f"sap={self.sap_code}, confidence={self.confidence:.2f})"
        )
