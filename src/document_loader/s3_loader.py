"""S3 document loader for reading catalog documents."""

import logging
import re
from abc import ABC, abstractmethod
from typing import Optional

import boto3
from botocore.exceptions import ClientError

from ..models.document import (
    Document,
    FileMetadata,
    Material,
    MaterialFolderInfo,
    MaterialImage,
    MaterialIndex,
)
from .index_parser import ExcelIndexParser
from .parsers import DocumentParserFactory

logger = logging.getLogger(__name__)


class DocumentLoader(ABC):
    """Abstract base class for document loaders."""

    @abstractmethod
    def load_material_index(self) -> Optional[MaterialIndex]:
        """Load material index from source.
        
        Returns:
            MaterialIndex object or None if loading fails
        """
        pass

    @abstractmethod
    def load_documents_for_material(
        self, sap_code: str
    ) -> list[Document]:
        """Load all documents for a specific material.
        
        Args:
            sap_code: SAP code of the material
            
        Returns:
            List of Document objects
        """
        pass

    @abstractmethod
    def load_images_for_material(
        self, sap_code: str
    ) -> list[MaterialImage]:
        """Load all images for a specific material.
        
        Args:
            sap_code: SAP code of the material
            
        Returns:
            List of MaterialImage objects
        """
        pass


class S3DocumentLoader(DocumentLoader):
    """Loads documents from AWS S3 bucket following the catalog structure.
    
    Expected S3 structure:
    - TablaMateriales.xlsx (master index)
    - SAP_CODE - Material Name/ (folder per material)
      - *.pdf, *.docx, *.xlsx (documents)
      - *.jpg, *.jpeg, *.png (images)
    
    Args:
        bucket_name: S3 bucket name
        region_name: AWS region name
        prefix: Optional S3 prefix to filter materials
    """

    def __init__(
        self,
        bucket_name: str,
        region_name: str = "us-east-1",
        prefix: str = "",
    ):
        """Initialize S3 document loader."""
        self.bucket_name = bucket_name
        self.region_name = region_name
        self.prefix = prefix
        self.s3_client = boto3.client("s3", region_name=region_name)
        self._material_index: Optional[MaterialIndex] = None
        self._index_parser = ExcelIndexParser()
        
        logger.info(
            f"Initialized S3DocumentLoader for bucket: {bucket_name}"
        )

    def load_material_index(self) -> Optional[MaterialIndex]:
        """Load and parse TablaMateriales.xlsx from S3.
        
        Returns:
            MaterialIndex object or None if loading fails
        """
        try:
            logger.info("Loading material index from S3...")
            
            # Load TablaMateriales.xlsx from S3
            response = self.s3_client.get_object(
                Bucket=self.bucket_name,
                Key="TablaMateriales.xlsx",
            )
            content = response["Body"].read()
            
            # Parse Excel file
            index = self._index_parser.parse(content)
            
            if index:
                self._material_index = index
                logger.info(f"✓ Loaded {len(index)} materials from index")
                
                # Validate index
                is_valid, issues = self._index_parser.validate_index(index)
                if not is_valid:
                    for issue in issues:
                        logger.warning(f"Index issue: {issue}")
                
                return index
            else:
                logger.error("Failed to parse TablaMateriales.xlsx")
                return None

        except ClientError as e:
            logger.error(f"Failed to load TablaMateriales.xlsx: {e}")
            return None
        except Exception as e:
            logger.error(f"Error loading material index: {e}")
            return None

    def load_documents_for_material(
        self, sap_code: str
    ) -> list[Document]:
        """Load all documents for a material by SAP code.
        
        Args:
            sap_code: SAP code of the material
            
        Returns:
            List of Document objects
        """
        # Ensure we have the index
        if not self._material_index:
            self.load_material_index()

        if not self._material_index:
            logger.warning("Cannot load documents - material index not loaded")
            return []

        # Find material in index
        material = self._material_index.get_by_sap(sap_code)
        if not material:
            logger.warning(f"Material SAP {sap_code} not found in index")
            return []

        # Find the material folder in S3
        folder_key = self._get_material_folder_key(sap_code, material)
        if not folder_key:
            logger.warning(
                f"Could not find S3 folder for SAP {sap_code}"
            )
            return []

        logger.info(f"Loading documents from: {folder_key}")
        documents = []

        try:
            # List all objects in the material folder
            paginator = self.s3_client.get_paginator("list_objects_v2")
            pages = paginator.paginate(
                Bucket=self.bucket_name,
                Prefix=folder_key,
            )

            for page in pages:
                if "Contents" not in page:
                    continue

                for obj in page["Contents"]:
                    key = obj["Key"]
                    
                    # Skip the folder itself and subdirectories
                    if key.endswith("/"):
                        continue
                    
                    # Skip the material folder name itself
                    if key == folder_key:
                        continue

                    # Skip images (handled separately)
                    if key.lower().endswith(
                        (".jpg", ".jpeg", ".png", ".gif", ".bmp")
                    ):
                        continue

                    doc = self._load_document(key, sap_code)
                    if doc:
                        documents.append(doc)

            logger.info(
                f"✓ Loaded {len(documents)} documents for SAP {sap_code}"
            )
            return documents

        except ClientError as e:
            logger.error(f"Error loading documents: {e}")
            return []

    def load_images_for_material(
        self, sap_code: str
    ) -> list[MaterialImage]:
        """Load all images for a material by SAP code.
        
        Args:
            sap_code: SAP code of the material
            
        Returns:
            List of MaterialImage objects
        """
        # Ensure we have the index
        if not self._material_index:
            self.load_material_index()

        if not self._material_index:
            logger.warning("Cannot load images - material index not loaded")
            return []

        # Find material in index
        material = self._material_index.get_by_sap(sap_code)
        if not material:
            logger.warning(f"Material SAP {sap_code} not found in index")
            return []

        # Find the material folder in S3
        folder_key = self._get_material_folder_key(sap_code, material)
        if not folder_key:
            logger.warning(
                f"Could not find S3 folder for SAP {sap_code}"
            )
            return []

        logger.info(f"Loading images from: {folder_key}")
        images = []

        try:
            # List all objects in the material folder
            paginator = self.s3_client.get_paginator("list_objects_v2")
            pages = paginator.paginate(
                Bucket=self.bucket_name,
                Prefix=folder_key,
            )

            for page in pages:
                if "Contents" not in page:
                    continue

                for obj in page["Contents"]:
                    key = obj["Key"]
                    
                    # Only get image files
                    if not key.lower().endswith(
                        (".jpg", ".jpeg", ".png", ".gif", ".bmp", ".tiff")
                    ):
                        continue

                    filename = key.split("/")[-1]
                    s3_url = f"s3://{self.bucket_name}/{key}"

                    image = MaterialImage(
                        filename=filename,
                        s3_url=s3_url,
                        sap_code=sap_code,
                    )
                    images.append(image)

            logger.info(
                f"✓ Found {len(images)} images for SAP {sap_code}"
            )
            return images

        except ClientError as e:
            logger.error(f"Error loading images: {e}")
            return []

    def _get_material_folder_key(
        self, sap_code: str, material: Material
    ) -> Optional[str]:
        """Find the S3 folder key for a material.
        
        Expected folder name format: "SAP_CODE - Material Name"
        
        Args:
            sap_code: SAP code of the material
            material: Material object
            
        Returns:
            S3 folder key (with trailing /) or None if not found
        """
        expected_folder = f"{sap_code} - {material.name}/"
        
        try:
            # Try exact match first
            response = self.s3_client.list_objects_v2(
                Bucket=self.bucket_name,
                Prefix=expected_folder,
                MaxKeys=1,
            )

            if response.get("Contents"):
                return expected_folder

            # Try partial match on SAP code
            logger.debug(
                f"Exact folder not found. Searching for SAP {sap_code}..."
            )
            response = self.s3_client.list_objects_v2(
                Bucket=self.bucket_name,
                Prefix=f"{sap_code} -",
                Delimiter="/",
            )

            if response.get("CommonPrefixes"):
                # Return the first matching folder
                return response["CommonPrefixes"][0]["Prefix"]

            logger.warning(f"No S3 folder found for SAP {sap_code}")
            return None

        except ClientError as e:
            logger.error(f"Error finding material folder: {e}")
            return None

    def _load_document(
        self, s3_key: str, sap_code: str
    ) -> Optional[Document]:
        """Load and parse a single document from S3.
        
        Args:
            s3_key: S3 object key
            sap_code: Associated SAP code
            
        Returns:
            Document object or None if loading fails
        """
        try:
            # Download the file
            response = self.s3_client.get_object(
                Bucket=self.bucket_name,
                Key=s3_key,
            )
            content = response["Body"].read()

            # Get filename
            filename = s3_key.split("/")[-1]
            file_ext = filename.split(".")[-1].upper()

            # Parse the document
            parser = DocumentParserFactory.get_parser(filename)
            if not parser:
                logger.warning(
                    f"No parser found for {filename}. "
                    f"Storing raw metadata."
                )
                text_content = f"[File: {filename}] [Type: {file_ext}]"
            else:
                text_content = parser.parse(content)
                if not text_content:
                    logger.warning(
                        f"Failed to extract text from {filename}"
                    )
                    text_content = f"[File: {filename}] [Parsing failed]"

            # Create Document object
            document = Document(
                id=s3_key,
                title=filename,
                content=text_content,
                source=f"s3://{self.bucket_name}/{s3_key}",
                document_type=file_ext,
                sap_code=sap_code,
                metadata={
                    "bucket": self.bucket_name,
                    "key": s3_key,
                    "size": len(content),
                    "last_modified": response.get(
                        "LastModified"
                    ).isoformat() if response.get("LastModified") else None,
                },
            )

            logger.debug(f"✓ Loaded document: {filename}")
            return document

        except ClientError as e:
            logger.warning(f"Error loading document {s3_key}: {e}")
            return None
    def find_material_folder_by_name(
        self, material_name: str
    ) -> Optional[tuple[str, str]]:
        """Find material folder by exact material name.
        
        Args:
            material_name: Exact material name to find
            
        Returns:
            Tuple of (sap_code, folder_key) or None if not found
        """
        # Ensure we have the index
        if not self._material_index:
            self.load_material_index()

        if not self._material_index:
            logger.warning("Cannot search - material index not loaded")
            return None

        # Search for exact match in the index
        name_lower = material_name.lower()
        for material in self._material_index.materials:
            if material.name.lower() == name_lower:
                # Found exact match, now find the folder
                folder_key = self._get_material_folder_key(
                    material.sap_code, material
                )
                if folder_key:
                    logger.info(
                        f"✓ Found material '{material_name}' "
                        f"with SAP {material.sap_code}"
                    )
                    return (material.sap_code, folder_key)

        logger.warning(f"No exact match found for material: {material_name}")
        return None

    def get_material_folder_info(
        self, sap_code: str
    ) -> Optional[MaterialFolderInfo]:
        """Get complete information about a material's folder and contents.
        
        Returns comprehensive metadata including:
        - All files with metadata (name, type, path, URL, size, date)
        - Separated documents and images
        - Folder statistics
        
        Args:
            sap_code: SAP code of the material
            
        Returns:
            MaterialFolderInfo with all metadata or None if not found
        """
        # Ensure we have the index
        if not self._material_index:
            self.load_material_index()

        if not self._material_index:
            logger.warning("Cannot retrieve folder info - index not loaded")
            return None

        # Find material in index
        material = self._material_index.get_by_sap(sap_code)
        if not material:
            logger.warning(f"Material SAP {sap_code} not found in index")
            return None

        # Find the material folder
        folder_key = self._get_material_folder_key(sap_code, material)
        if not folder_key:
            logger.warning(f"Could not find S3 folder for SAP {sap_code}")
            return None

        logger.info(f"Retrieving folder info for: {folder_key}")

        documents = []
        images = []
        total_size = 0

        try:
            # List all objects in the material folder
            paginator = self.s3_client.get_paginator("list_objects_v2")
            pages = paginator.paginate(
                Bucket=self.bucket_name,
                Prefix=folder_key,
            )

            for page in pages:
                if "Contents" not in page:
                    continue

                for obj in page["Contents"]:
                    key = obj["Key"]

                    # Skip the folder itself
                    if key.endswith("/") or key == folder_key:
                        continue

                    filename = key.split("/")[-1]
                    file_size = obj.get("Size", 0)
                    last_modified = obj.get("LastModified")
                    total_size += file_size

                    # Determine file type and category
                    file_ext = filename.split(".")[-1].upper()
                    s3_url = f"s3://{self.bucket_name}/{key}"

                    # Determine MIME type
                    mime_type = self._get_mime_type(filename)

                    # Create file metadata
                    file_meta = FileMetadata(
                        file_name=filename,
                        file_type=file_ext,
                        file_path=key,
                        file_url=s3_url,
                        file_size_bytes=file_size,
                        content_type=mime_type,
                        last_modified=last_modified,
                    )

                    # Sort into documents vs images
                    if filename.lower().endswith(
                        (".jpg", ".jpeg", ".png", ".gif", ".bmp", ".tiff")
                    ):
                        file_meta.category = "image"
                        images.append(file_meta)
                    elif filename.lower().endswith(
                        (
                            ".pdf",
                            ".docx",
                            ".doc",
                            ".xlsx",
                            ".xls",
                            ".txt",
                        )
                    ):
                        file_meta.category = "document"
                        documents.append(file_meta)

            # Sort documents and images by name
            documents.sort(key=lambda x: x.file_name)
            images.sort(key=lambda x: x.file_name)

            # Create MaterialFolderInfo
            folder_url = f"s3://{self.bucket_name}/{folder_key}"
            folder_info = MaterialFolderInfo(
                sap_code=sap_code,
                material_name=material.name,
                folder_path=folder_key,
                folder_url=folder_url,
                documents=documents,
                images=images,
                total_files=len(documents) + len(images),
                folder_size_bytes=total_size,
            )

            logger.info(
                f"✓ Retrieved folder info: "
                f"{len(documents)} docs, {len(images)} images, "
                f"{total_size} bytes"
            )
            return folder_info

        except ClientError as e:
            logger.error(f"Error retrieving folder info: {e}")
            return None

    def list_all_files_in_folder(
        self, sap_code: str
    ) -> tuple[list[FileMetadata], list[FileMetadata]]:
        """List all files in a material folder separated by type.
        
        Args:
            sap_code: SAP code of the material
            
        Returns:
            Tuple of (documents, images) - lists of FileMetadata objects
        """
        folder_info = self.get_material_folder_info(sap_code)

        if not folder_info:
            logger.warning(
                f"Cannot list files for SAP {sap_code} - "
                f"folder info not retrieved"
            )
            return [], []

        return folder_info.documents, folder_info.images

    @staticmethod
    def _get_mime_type(filename: str) -> str:
        """Get MIME type for a file based on extension.
        
        Args:
            filename: Filename to check
            
        Returns:
            MIME type string
        """
        ext = filename.lower().split(".")[-1]

        mime_types = {
            "pdf": "application/pdf",
            "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            "doc": "application/msword",
            "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            "xls": "application/vnd.ms-excel",
            "txt": "text/plain",
            "jpg": "image/jpeg",
            "jpeg": "image/jpeg",
            "png": "image/png",
            "gif": "image/gif",
            "bmp": "image/bmp",
            "tiff": "image/tiff",
        }

        return mime_types.get(ext, "application/octet-stream")
