"""Tests for enhanced S3 document loader with file metadata capabilities."""

from datetime import datetime
from unittest.mock import MagicMock, patch

import pytest

from src.document_loader.s3_loader import S3DocumentLoader
from src.models.document import (
    FileMetadata,
    Material,
    MaterialFolderInfo,
    MaterialIndex,
)


class TestFileMetadata:
    """Tests for FileMetadata model."""

    def test_create_file_metadata(self) -> None:
        """Test creating file metadata."""
        file_meta = FileMetadata(
            file_name="specification.pdf",
            file_type="PDF",
            file_path="s3://bucket/1102214 - Valve/spec.pdf",
            file_url="s3://bucket/1102214 - Valve/spec.pdf",
            file_size_bytes=2048000,
            content_type="application/pdf",
            category="document",
        )

        assert file_meta.file_name == "specification.pdf"
        assert file_meta.file_type == "PDF"
        assert file_meta.category == "document"
        assert file_meta.file_size_bytes == 2048000

    def test_file_metadata_image(self) -> None:
        """Test file metadata for image."""
        file_meta = FileMetadata(
            file_name="front_view.jpg",
            file_type="JPG",
            file_path="s3://bucket/1102214 - Valve/front_view.jpg",
            file_url="s3://bucket/1102214 - Valve/front_view.jpg",
            file_size_bytes=512000,
            content_type="image/jpeg",
            category="image",
        )

        assert file_meta.category == "image"
        assert file_meta.content_type == "image/jpeg"

    def test_file_metadata_repr(self) -> None:
        """Test string representation of file metadata."""
        file_meta = FileMetadata(
            file_name="document.docx",
            file_type="DOCX",
            file_path="path",
            file_url="url",
            file_size_bytes=100,
            content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        )

        repr_str = repr(file_meta)
        assert "document.docx" in repr_str
        assert "DOCX" in repr_str


class TestMaterialFolderInfo:
    """Tests for MaterialFolderInfo model."""

    def test_create_folder_info(self) -> None:
        """Test creating folder info."""
        docs = [
            FileMetadata(
                file_name="spec.pdf",
                file_type="PDF",
                file_path="path1",
                file_url="url1",
                file_size_bytes=1000,
                content_type="application/pdf",
            ),
            FileMetadata(
                file_name="manual.docx",
                file_type="DOCX",
                file_path="path2",
                file_url="url2",
                file_size_bytes=2000,
                content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            ),
        ]

        images = [
            FileMetadata(
                file_name="front.jpg",
                file_type="JPG",
                file_path="path3",
                file_url="url3",
                file_size_bytes=500000,
                content_type="image/jpeg",
                category="image",
            ),
        ]

        folder_info = MaterialFolderInfo(
            sap_code="1102214",
            material_name="Válvula seg.sup. párbol",
            folder_path="1102214 - Válvula seg.sup. párbol/",
            folder_url="s3://bucket/1102214 - Válvula seg.sup. párbol/",
            documents=docs,
            images=images,
            total_files=3,
            folder_size_bytes=503000,
        )

        assert folder_info.sap_code == "1102214"
        assert len(folder_info.documents) == 2
        assert len(folder_info.images) == 1
        assert folder_info.total_files == 3
        assert folder_info.folder_size_bytes == 503000

    def test_folder_info_empty_folder(self) -> None:
        """Test folder info for empty folder."""
        folder_info = MaterialFolderInfo(
            sap_code="9999999",
            material_name="Empty Material",
            folder_path="9999999 - Empty Material/",
            folder_url="s3://bucket/9999999 - Empty Material/",
            documents=[],
            images=[],
            total_files=0,
            folder_size_bytes=0,
        )

        assert folder_info.total_files == 0
        assert folder_info.folder_size_bytes == 0
        assert len(folder_info.documents) == 0
        assert len(folder_info.images) == 0

    def test_folder_info_repr(self) -> None:
        """Test string representation of folder info."""
        folder_info = MaterialFolderInfo(
            sap_code="1102214",
            material_name="Valve",
            folder_path="path",
            folder_url="url",
            total_files=5,
        )

        repr_str = repr(folder_info)
        assert "1102214" in repr_str
        assert "Valve" in repr_str
        assert "files=5" in repr_str


class TestGetMimeType:
    """Tests for MIME type detection."""

    def test_mime_type_pdf(self) -> None:
        """Test MIME type for PDF."""
        mime = S3DocumentLoader._get_mime_type("document.pdf")
        assert mime == "application/pdf"

    def test_mime_type_docx(self) -> None:
        """Test MIME type for DOCX."""
        mime = S3DocumentLoader._get_mime_type("manual.docx")
        assert mime == "application/vnd.openxmlformats-officedocument.wordprocessingml.document"

    def test_mime_type_xlsx(self) -> None:
        """Test MIME type for XLSX."""
        mime = S3DocumentLoader._get_mime_type("prices.xlsx")
        assert mime == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"

    def test_mime_type_image_jpeg(self) -> None:
        """Test MIME type for JPEG image."""
        mime = S3DocumentLoader._get_mime_type("photo.jpg")
        assert mime == "image/jpeg"

    def test_mime_type_image_png(self) -> None:
        """Test MIME type for PNG image."""
        mime = S3DocumentLoader._get_mime_type("diagram.png")
        assert mime == "image/png"

    def test_mime_type_unknown(self) -> None:
        """Test MIME type for unknown extension."""
        mime = S3DocumentLoader._get_mime_type("unknown.xyz")
        assert mime == "application/octet-stream"

    def test_mime_type_case_insensitive(self) -> None:
        """Test MIME type detection is case-insensitive."""
        mime_lower = S3DocumentLoader._get_mime_type("document.pdf")
        mime_upper = S3DocumentLoader._get_mime_type("DOCUMENT.PDF")

        assert mime_lower == mime_upper


@patch("src.document_loader.s3_loader.boto3.client")
class TestFindMaterialFolderByName:
    """Tests for finding material folder by name."""

    def test_find_by_exact_name(self, mock_boto3):
        """Test finding material by exact name."""
        # Setup mock index
        material = Material(sap_code="1102214", name="Válvula seg.sup. párbol")
        index = MaterialIndex()
        index.add_material(material)

        loader = S3DocumentLoader("test-bucket")
        loader._material_index = index

        # Mock S3 response for folder lookup
        loader.s3_client.list_objects_v2 = MagicMock(
            return_value={"Contents": [{"Key": "1102214 - Válvula seg.sup. párbol/"}]}
        )

        result = loader.find_material_folder_by_name(
            "Válvula seg.sup. párbol"
        )

        assert result is not None
        assert result[0] == "1102214"
        assert "1102214" in result[1]

    def test_find_by_name_not_found(self, mock_boto3):
        """Test finding material by name when not found."""
        index = MaterialIndex()
        loader = S3DocumentLoader("test-bucket")
        loader._material_index = index

        result = loader.find_material_folder_by_name("Nonexistent Material")

        assert result is None

    def test_find_by_name_case_insensitive(self, mock_boto3):
        """Test finding material by name is case-insensitive."""
        material = Material(sap_code="2045001", name="Motor AC 1.5 kW")
        index = MaterialIndex()
        index.add_material(material)

        loader = S3DocumentLoader("test-bucket")
        loader._material_index = index

        loader.s3_client.list_objects_v2 = MagicMock(
            return_value={"Contents": [{"Key": "2045001 - Motor AC 1.5 kW/"}]}
        )

        # Query with different case
        result = loader.find_material_folder_by_name("motor ac 1.5 kw")

        assert result is not None
        assert result[0] == "2045001"


@patch("src.document_loader.s3_loader.boto3.client")
class TestGetMaterialFolderInfo:
    """Tests for getting complete folder information."""

    def test_get_folder_info_with_documents_and_images(
        self, mock_boto3
    ) -> None:
        """Test getting folder info with mixed file types."""
        # Setup mock index
        material = Material(sap_code="1102214", name="Valve")
        index = MaterialIndex()
        index.add_material(material)

        loader = S3DocumentLoader("test-bucket")
        loader._material_index = index

        # Mock list_objects_v2 to return folder structure
        loader.s3_client.list_objects_v2 = MagicMock(
            return_value={"Contents": [{"Key": "1102214 - Valve/"}]}
        )
        loader.s3_client.get_paginator = MagicMock()

        # Create mock paginator for the paginate() call
        mock_paginator = MagicMock()
        loader.s3_client.get_paginator.return_value = mock_paginator

        mock_page = {
            "Contents": [
                {
                    "Key": "1102214 - Valve/spec.pdf",
                    "Size": 1000000,
                    "LastModified": datetime.utcnow(),
                },
                {
                    "Key": "1102214 - Valve/manual.docx",
                    "Size": 2000000,
                    "LastModified": datetime.utcnow(),
                },
                {
                    "Key": "1102214 - Valve/front.jpg",
                    "Size": 500000,
                    "LastModified": datetime.utcnow(),
                },
                {
                    "Key": "1102214 - Valve/side.jpg",
                    "Size": 480000,
                    "LastModified": datetime.utcnow(),
                },
            ]
        }

        mock_paginator.paginate.return_value = [mock_page]

        # Call the method
        folder_info = loader.get_material_folder_info("1102214")

        assert folder_info is not None
        assert folder_info.sap_code == "1102214"
        assert len(folder_info.documents) == 2
        assert len(folder_info.images) == 2
        assert folder_info.total_files == 4
        assert folder_info.folder_size_bytes == 3980000

    def test_get_folder_info_documents_only(
        self, mock_boto3
    ) -> None:
        """Test getting folder info with only documents."""
        material = Material(sap_code="2045001", name="Motor")
        index = MaterialIndex()
        index.add_material(material)

        loader = S3DocumentLoader("test-bucket")
        loader._material_index = index

        loader.s3_client.get_paginator = MagicMock()
        mock_paginator = MagicMock()
        loader.s3_client.get_paginator.return_value = mock_paginator

        mock_page = {
            "Contents": [
                {
                    "Key": "2045001 - Motor/spec.pdf",
                    "Size": 1000000,
                    "LastModified": datetime.utcnow(),
                },
                {
                    "Key": "2045001 - Motor/pricing.xlsx",
                    "Size": 500000,
                    "LastModified": datetime.utcnow(),
                },
            ]
        }

        mock_paginator.paginate.return_value = [mock_page]

        folder_info = loader.get_material_folder_info("2045001")

        assert folder_info is not None
        assert len(folder_info.documents) == 2
        assert len(folder_info.images) == 0
        assert all(
            d.category == "document" for d in folder_info.documents
        )

    def test_get_folder_info_images_only(self, mock_boto3):
        """Test getting folder info with only images."""
        material = Material(sap_code="3001500", name="Part")
        index = MaterialIndex()
        index.add_material(material)

        loader = S3DocumentLoader("test-bucket")
        loader._material_index = index

        loader.s3_client.get_paginator = MagicMock()
        mock_paginator = MagicMock()
        loader.s3_client.get_paginator.return_value = mock_paginator

        mock_page = {
            "Contents": [
                {
                    "Key": "3001500 - Part/front.jpg",
                    "Size": 300000,
                    "LastModified": datetime.utcnow(),
                },
                {
                    "Key": "3001500 - Part/back.png",
                    "Size": 400000,
                    "LastModified": datetime.utcnow(),
                },
            ]
        }

        mock_paginator.paginate.return_value = [mock_page]

        folder_info = loader.get_material_folder_info("3001500")

        assert folder_info is not None
        assert len(folder_info.images) == 2
        assert len(folder_info.documents) == 0
        assert all(i.category == "image" for i in folder_info.images)

    def test_get_folder_info_material_not_found(
        self, mock_boto3
    ) -> None:
        """Test getting folder info when material not in index."""
        index = MaterialIndex()
        loader = S3DocumentLoader("test-bucket")
        loader._material_index = index

        folder_info = loader.get_material_folder_info("9999999")

        assert folder_info is None

    def test_get_folder_info_empty_folder(self, mock_boto3):
        """Test getting folder info for empty folder."""
        material = Material(sap_code="4002700", name="Empty")
        index = MaterialIndex()
        index.add_material(material)

        loader = S3DocumentLoader("test-bucket")
        loader._material_index = index

        loader.s3_client.get_paginator = MagicMock()
        mock_paginator = MagicMock()
        loader.s3_client.get_paginator.return_value = mock_paginator

        mock_paginator.paginate.return_value = [{"Contents": []}]

        folder_info = loader.get_material_folder_info("4002700")

        assert folder_info is not None
        assert folder_info.total_files == 0
        assert folder_info.folder_size_bytes == 0

    def test_file_metadata_includes_all_info(self, mock_boto3):
        """Test that file metadata includes all required information."""
        material = Material(sap_code="1102214", name="Valve")
        index = MaterialIndex()
        index.add_material(material)

        loader = S3DocumentLoader("test-bucket")
        loader._material_index = index

        loader.s3_client.get_paginator = MagicMock()
        mock_paginator = MagicMock()
        loader.s3_client.get_paginator.return_value = mock_paginator

        mock_page = {
            "Contents": [
                {
                    "Key": "1102214 - Valve/spec.pdf",
                    "Size": 1000000,
                    "LastModified": datetime(2026, 3, 10, 14, 30),
                },
            ]
        }

        mock_paginator.paginate.return_value = [mock_page]

        folder_info = loader.get_material_folder_info("1102214")

        assert folder_info is not None
        doc = folder_info.documents[0]

        # Verify all required metadata fields
        assert doc.file_name == "spec.pdf"
        assert doc.file_type == "PDF"
        assert doc.file_path == "1102214 - Valve/spec.pdf"
        assert "s3://test-bucket" in doc.file_url
        assert doc.file_size_bytes == 1000000
        assert doc.content_type == "application/pdf"
        assert doc.last_modified is not None
        assert doc.category == "document"


@patch("src.document_loader.s3_loader.boto3.client")
class TestListAllFilesInFolder:
    """Tests for listing all files in folder."""

    def test_list_all_files_returns_separated_lists(
        self, mock_boto3
    ) -> None:
        """Test that list_all_files returns separated documents and images."""
        material = Material(sap_code="1102214", name="Valve")
        index = MaterialIndex()
        index.add_material(material)

        loader = S3DocumentLoader("test-bucket")
        loader._material_index = index

        loader.s3_client.get_paginator = MagicMock()
        mock_paginator = MagicMock()
        loader.s3_client.get_paginator.return_value = mock_paginator

        mock_page = {
            "Contents": [
                {
                    "Key": "1102214 - Valve/spec.pdf",
                    "Size": 1000000,
                    "LastModified": datetime.utcnow(),
                },
                {
                    "Key": "1102214 - Valve/photo.jpg",
                    "Size": 500000,
                    "LastModified": datetime.utcnow(),
                },
            ]
        }

        mock_paginator.paginate.return_value = [mock_page]

        documents, images = loader.list_all_files_in_folder("1102214")

        assert len(documents) == 1
        assert len(images) == 1
        assert documents[0].file_type == "PDF"
        assert images[0].file_type == "JPG"

    def test_list_all_files_no_folder(self, mock_boto3):
        """Test listing files when folder doesn't exist."""
        index = MaterialIndex()
        loader = S3DocumentLoader("test-bucket")
        loader._material_index = index

        documents, images = loader.list_all_files_in_folder("9999999")

        assert documents == []
        assert images == []


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
