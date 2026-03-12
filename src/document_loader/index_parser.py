"""Parser for TablaMateriales.xlsx index file."""

import logging
from io import BytesIO
from typing import Optional

from ..models.document import Material, MaterialIndex

try:
    import openpyxl
except ImportError:
    openpyxl = None

logger = logging.getLogger(__name__)


class ExcelIndexParser:
    """Parses the TablaMateriales.xlsx Excel index file.
    
    Expected columns (required):
    - SAP_CODE or SAP or CODE: Material SAP code
    - Material_Name or Name or NOMBRE: Material name
    
    Optional columns:
    - Category, Supplier, etc.
    """

    def parse(self, content: bytes) -> Optional[MaterialIndex]:
        """Parse Excel index file.
        
        Args:
            content: Raw bytes of the XLSX file
            
        Returns:
            MaterialIndex object or None if parsing failed
        """
        if not openpyxl:
            logger.error("openpyxl not installed. Cannot parse Excel files.")
            return None

        try:
            workbook = openpyxl.load_workbook(BytesIO(content))
            
            # Find the first sheet (assume it's the main data sheet)
            ws = workbook.active
            if not ws:
                logger.error("No worksheets found in Excel file.")
                return None

            logger.debug(f"Parsing worksheet: {ws.title}")

            # Parse header row to find column indices
            header_row = ws[1]
            headers = {
                cell.value.lower() if cell.value else "": idx
                for idx, cell in enumerate(header_row, 1)
            }

            # Find SAP code column
            sap_col = None
            for key in ["sap_code", "sap", "code"]:
                if key in headers:
                    sap_col = headers[key]
                    break

            # Find material name column
            name_col = None
            for key in ["material_name", "name", "nombre"]:
                if key in headers:
                    name_col = headers[key]
                    break

            if not sap_col or not name_col:
                logger.error(
                    f"Required columns not found. "
                    f"Headers: {list(headers.keys())}"
                )
                return None

            logger.info(f"SAP column: {sap_col}, Name column: {name_col}")

            # Parse materials
            material_index = MaterialIndex()
            row_count = 0

            for row_idx, row in enumerate(ws.iter_rows(min_row=2), 2):
                sap_code = row[sap_col - 1].value
                material_name = row[name_col - 1].value

                if not sap_code or not material_name:
                    continue

                # Clean and prepare data
                sap_code = str(sap_code).strip()
                material_name = str(material_name).strip()

                # Extract other columns as metadata
                metadata = {}
                for col_name, col_idx in headers.items():
                    if col_name not in ["sap_code", "sap", "code",
                                        "material_name", "name", "nombre"]:
                        cell_value = row[col_idx - 1].value
                        if cell_value:
                            metadata[col_name] = cell_value

                # Create material object
                material = Material(
                    sap_code=sap_code,
                    name=material_name,
                    metadata=metadata,
                )

                material_index.add_material(material)
                row_count += 1

            logger.info(
                f"Successfully parsed {row_count} materials from index"
            )
            return material_index

        except Exception as e:
            logger.error(f"Error parsing Excel index: {e}")
            return None

    @staticmethod
    def validate_index(material_index: MaterialIndex) -> tuple[bool, list[str]]:
        """Validate the parsed index.
        
        Args:
            material_index: MaterialIndex to validate
            
        Returns:
            Tuple of (is_valid, list of issues)
        """
        issues = []

        if len(material_index) == 0:
            issues.append("Index is empty - no materials found")

        # Check for duplicates
        seen_sap = {}
        for material in material_index.materials:
            if material.sap_code in seen_sap:
                issues.append(
                    f"Duplicate SAP code: {material.sap_code} "
                    f"({material.name} and {seen_sap[material.sap_code]})"
                )
            seen_sap[material.sap_code] = material.name

        return len(issues) == 0, issues
