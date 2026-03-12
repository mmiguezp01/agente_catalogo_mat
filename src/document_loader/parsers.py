"""Document parsers for different file formats."""

import logging
from abc import ABC, abstractmethod
from typing import Optional

try:
    import PyPDF2
except ImportError:
    PyPDF2 = None

try:
    from docx import Document as DocxDocument
except ImportError:
    DocxDocument = None

try:
    import openpyxl
except ImportError:
    openpyxl = None

try:
    from PIL import Image
except ImportError:
    Image = None

logger = logging.getLogger(__name__)


class DocumentParser(ABC):
    """Abstract base class for document parsers."""

    @abstractmethod
    def parse(self, file_path: str) -> Optional[str]:
        """Parse document and extract text.
        
        Args:
            file_path: Path or S3 key to the document
            
        Returns:
            Extracted text or None if parsing failed
        """
        pass

    @abstractmethod
    def can_parse(self, filename: str) -> bool:
        """Check if parser can handle this file type.
        
        Args:
            filename: Name of the file
            
        Returns:
            True if parser can handle this file
        """
        pass


class PDFParser(DocumentParser):
    """Parser for PDF documents."""

    def can_parse(self, filename: str) -> bool:
        """Check if file is a PDF."""
        return filename.lower().endswith(".pdf")

    def parse(self, content: bytes) -> Optional[str]:
        """Parse PDF content and extract text.
        
        Args:
            content: Raw bytes of the PDF file
            
        Returns:
            Extracted text or None if parsing failed
        """
        if not PyPDF2:
            logger.warning("PyPDF2 not installed. Cannot parse PDF.")
            return None

        try:
            pdf_reader = PyPDF2.PdfReader(
                content if hasattr(content, "read") else
                __import__("io").BytesIO(content)
            )
            text = ""
            
            for page_num in range(len(pdf_reader.pages)):
                page = pdf_reader.pages[page_num]
                text += page.extract_text()
                text += f"\n[Page {page_num + 1}]\n"
            
            logger.debug(f"Successfully parsed PDF ({len(text)} chars)")
            return text.strip() if text else None

        except Exception as e:
            logger.error(f"Error parsing PDF: {e}")
            return None


class DocxParser(DocumentParser):
    """Parser for Word documents."""

    def can_parse(self, filename: str) -> bool:
        """Check if file is a DOCX."""
        return filename.lower().endswith(".docx")

    def parse(self, content: bytes) -> Optional[str]:
        """Parse DOCX content and extract text.
        
        Args:
            content: Raw bytes of the DOCX file
            
        Returns:
            Extracted text or None if parsing failed
        """
        if not DocxDocument:
            logger.warning("python-docx not installed. Cannot parse DOCX.")
            return None

        try:
            import io
            doc = DocxDocument(io.BytesIO(content))
            text = ""
            
            for para in doc.paragraphs:
                text += para.text + "\n"
            
            # Extract from tables
            for table in doc.tables:
                for row in table.rows:
                    for cell in row.cells:
                        text += cell.text + " "
                    text += "\n"
            
            logger.debug(f"Successfully parsed DOCX ({len(text)} chars)")
            return text.strip() if text else None

        except Exception as e:
            logger.error(f"Error parsing DOCX: {e}")
            return None


class XlsxParser(DocumentParser):
    """Parser for Excel documents."""

    def can_parse(self, filename: str) -> bool:
        """Check if file is an XLSX."""
        return filename.lower().endswith(".xlsx")

    def parse(self, content: bytes) -> Optional[str]:
        """Parse XLSX content and extract text.
        
        Args:
            content: Raw bytes of the XLSX file
            
        Returns:
            Extracted text representation or None if parsing failed
        """
        if not openpyxl:
            logger.warning("openpyxl not installed. Cannot parse XLSX.")
            return None

        try:
            import io
            workbook = openpyxl.load_workbook(io.BytesIO(content))
            text = ""
            
            for sheet in workbook.sheetnames:
                ws = workbook[sheet]
                text += f"\n[Sheet: {sheet}]\n"
                
                for row in ws.iter_rows():
                    row_text = []
                    for cell in row:
                        if cell.value is not None:
                            row_text.append(str(cell.value))
                    if row_text:
                        text += " | ".join(row_text) + "\n"
            
            logger.debug(f"Successfully parsed XLSX ({len(text)} chars)")
            return text.strip() if text else None

        except Exception as e:
            logger.error(f"Error parsing XLSX: {e}")
            return None


class TextParser(DocumentParser):
    """Parser for plain text documents."""

    def can_parse(self, filename: str) -> bool:
        """Check if file is text."""
        return filename.lower().endswith(
            (".txt", ".text", ".log", ".csv")
        )

    def parse(self, content: bytes) -> Optional[str]:
        """Parse text content.
        
        Args:
            content: Raw bytes of the text file
            
        Returns:
            Decoded text
        """
        try:
            text = (
                content.decode("utf-8")
                if isinstance(content, bytes)
                else content
            )
            logger.debug(f"Successfully parsed text ({len(text)} chars)")
            return text

        except Exception as e:
            logger.error(f"Error parsing text: {e}")
            return None


class ImageParser(DocumentParser):
    """Parser for image files (extracts metadata)."""

    def can_parse(self, filename: str) -> bool:
        """Check if file is an image."""
        return filename.lower().endswith(
            (".jpg", ".jpeg", ".png", ".gif", ".bmp", ".tiff")
        )

    def parse(self, content: bytes) -> Optional[str]:
        """Parse image and extract metadata.
        
        Args:
            content: Raw bytes of the image file
            
        Returns:
            Image metadata as text or None if parsing failed
        """
        if not Image:
            logger.warning("Pillow not installed. Cannot parse images.")
            return None

        try:
            import io
            img = Image.open(io.BytesIO(content))
            
            metadata = f"Image Metadata:\n"
            metadata += f"Format: {img.format}\n"
            metadata += f"Size: {img.size[0]}x{img.size[1]} pixels\n"
            metadata += f"Mode: {img.mode}\n"
            
            # Try to extract EXIF data if available
            if hasattr(img, "_getexif") and img._getexif():
                metadata += "EXIF Data: Present\n"
            
            logger.debug(f"Successfully parsed image metadata")
            return metadata

        except Exception as e:
            logger.warning(f"Could not extract full image metadata: {e}")
            return "Image file detected"


class DocumentParserFactory:
    """Factory for selecting appropriate document parser."""

    _parsers = [
        PDFParser(),
        DocxParser(),
        XlsxParser(),
        TextParser(),
        ImageParser(),
    ]

    @classmethod
    def get_parser(cls, filename: str) -> Optional[DocumentParser]:
        """Get appropriate parser for filename.
        
        Args:
            filename: Name of the file
            
        Returns:
            Appropriate DocumentParser or None
        """
        for parser in cls._parsers:
            if parser.can_parse(filename):
                return parser
        
        logger.warning(f"No parser found for {filename}")
        return None

    @classmethod
    def parse(cls, filename: str, content: bytes) -> Optional[str]:
        """Parse content using appropriate parser.
        
        Args:
            filename: Name of the file
            content: Raw bytes of the file
            
        Returns:
            Extracted text or None if parsing failed
        """
        parser = cls.get_parser(filename)
        if parser:
            return parser.parse(content)
        return None
