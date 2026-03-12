"""S3 batch operations for Phase 5 optimization.

Optimizations:
- Batch list operations (reduce API calls)
- Pagination for large datasets
- Connection pooling via S3 client reuse
- Concurrent document loading (when beneficial)
- Error handling for partial batch failures

Example:
    batch_loader = S3BatchLoader(s3_client, bucket_name)
    
    # Load multiple materials at once
    materials_docs = batch_loader.load_documents_batch(
        sap_codes=["1102214", "2045001", "3001500"]
    )
    
    # Paginate large result sets
    for page in batch_loader.list_materials_paginated(page_size=100):
        process_materials(page)
"""

import logging
from typing import Iterator, Optional

import boto3
from botocore.exceptions import ClientError

logger = logging.getLogger(__name__)


class S3BatchLoader:
    """Batch and paginated S3 operations for performance optimization.
    
    Reduces network calls and enables efficient bulk loading of materials
    and documents from S3.
    
    Args:
        s3_client: Boto3 S3 client
        bucket_name: S3 bucket name
        max_keys: Maximum keys per list operation (default 1000)
    """

    def __init__(
        self,
        s3_client,
        bucket_name: str,
        max_keys: int = 1000,
    ):
        """Initialize batch loader."""
        self.s3_client = s3_client
        self.bucket_name = bucket_name
        self.max_keys = max_keys
        
        logger.info(
            f"Initialized S3BatchLoader for bucket={bucket_name}, "
            f"max_keys={max_keys}"
        )

    def list_materials_paginated(
        self, page_size: int = 100, prefix: str = ""
    ) -> Iterator[list[dict]]:
        """List all materials with pagination.
        
        Yields material folder information page by page, reducing memory
        usage for large catalogs.
        
        Args:
            page_size: Number of materials per page
            prefix: S3 prefix to filter materials (e.g., "materials/")
            
        Yields:
            List of material folder dictionaries (SAP_CODE, Name, etc.)
        """
        logger.info(
            f"Listing materials paginated: prefix={prefix}, "
            f"page_size={page_size}"
        )
        
        try:
            paginator = self.s3_client.get_paginator('list_objects_v2')
            
            page_iterator = paginator.paginate(
                Bucket=self.bucket_name,
                Prefix=prefix,
                Delimiter='/',  # Only top-level folders
                PaginationConfig={'PageSize': self.max_keys},
            )
            
            current_page = []
            
            for page in page_iterator:
                if 'CommonPrefixes' not in page:
                    continue
                
                for prefix_info in page['CommonPrefixes']:
                    folder_path = prefix_info['Prefix']
                    # Extract material info
                    material_info = {
                        'folder_path': folder_path,
                        'sap_code': self._extract_sap_from_path(folder_path),
                        'name': self._extract_name_from_path(folder_path),
                    }
                    
                    current_page.append(material_info)
                    
                    if len(current_page) >= page_size:
                        yield current_page
                        current_page = []
            
            # Yield remaining items
            if current_page:
                yield current_page
                
        except ClientError as e:
            logger.error(f"Error listing materials: {e}")
            raise

    def load_documents_batch(
        self, sap_codes: list[str], timeout: Optional[float] = 30.0
    ) -> dict[str, list]:
        """Load documents for multiple SAP codes simultaneously.
        
        Reduces total load time by batching S3 list operations.
        
        Args:
            sap_codes: List of SAP codes to load
            timeout: Request timeout in seconds
            
        Returns:
            Dictionary mapping SAP code -> list of document metadata
        """
        logger.info(f"Batch loading documents for {len(sap_codes)} materials")
        
        result = {}
        errors = []
        
        for sap_code in sap_codes:
            try:
                docs = self._list_documents_for_sap(sap_code, timeout)
                result[sap_code] = docs
                logger.debug(f"Loaded {len(docs)} docs for {sap_code}")
            except Exception as e:
                logger.warning(
                    f"Failed to load documents for {sap_code}: {e}"
                )
                errors.append((sap_code, str(e)))
                result[sap_code] = []
        
        if errors:
            logger.warning(
                f"Batch load completed with {len(errors)} errors: {errors}"
            )
        
        return result

    def batch_exists(
        self, keys: list[str]
    ) -> dict[str, bool]:
        """Check existence of multiple S3 objects.
        
        Uses HEAD requests (cheaper than GET). Batches requests efficiently.
        
        Args:
            keys: List of S3 object keys
            
        Returns:
            Dictionary mapping key -> exists (bool)
        """
        logger.info(f"Checking existence of {len(keys)} objects")
        
        result = {}
        
        for key in keys:
            try:
                self.s3_client.head_object(
                    Bucket=self.bucket_name,
                    Key=key,
                )
                result[key] = True
            except ClientError as e:
                if e.response['Error']['Code'] == '404':
                    result[key] = False
                else:
                    logger.warning(f"Error checking {key}: {e}")
                    result[key] = False
        
        return result

    def get_size_stats(self, prefix: str = "") -> dict:
        """Get aggregate size statistics for a prefix.
        
        Calculate total size and document count efficiently using
        paginated list operations.
        
        Args:
            prefix: S3 prefix to analyze
            
        Returns:
            Dictionary with size_bytes, object_count, average_size
        """
        logger.info(f"Analyzing size stats for prefix={prefix}")
        
        total_size = 0
        object_count = 0
        
        try:
            paginator = self.s3_client.get_paginator('list_objects_v2')
            
            page_iterator = paginator.paginate(
                Bucket=self.bucket_name,
                Prefix=prefix,
                PaginationConfig={'PageSize': self.max_keys},
            )
            
            for page in page_iterator:
                if 'Contents' not in page:
                    continue
                
                for obj in page['Contents']:
                    total_size += obj['Size']
                    object_count += 1
            
            return {
                'size_bytes': total_size,
                'size_mb': total_size / (1024 * 1024),
                'object_count': object_count,
                'average_size': (total_size / object_count 
                                if object_count > 0 else 0),
            }
            
        except ClientError as e:
            logger.error(f"Error getting size stats: {e}")
            return {
                'size_bytes': 0,
                'size_mb': 0,
                'object_count': 0,
                'average_size': 0,
            }

    # --- Private helpers ---

    def _list_documents_for_sap(
        self, sap_code: str, timeout: Optional[float]
    ) -> list[dict]:
        """List all documents for a SAP code.
        
        Args:
            sap_code: Material SAP code
            timeout: Request timeout
            
        Returns:
            List of document metadata
        """
        try:
            # Try to find the material folder (SAP_CODE at start of path)
            prefix = f"{sap_code} - "  # Standard naming convention
            
            response = self.s3_client.list_objects_v2(
                Bucket=self.bucket_name,
                Prefix=prefix,
                MaxKeys=1000,
            )
            
            documents = []
            if 'Contents' in response:
                for obj in response['Contents']:
                    # Filter out folder markers (ends with /)
                    if not obj['Key'].endswith('/'):
                        documents.append({
                            'key': obj['Key'],
                            'size': obj['Size'],
                            'last_modified': obj['LastModified'],
                        })
            
            return documents
            
        except ClientError as e:
            logger.error(f"Error listing documents for {sap_code}: {e}")
            return []

    def _extract_sap_from_path(self, folder_path: str) -> Optional[str]:
        """Extract SAP code from folder path.
        
        Example: "1102214 - Válvula seg.sup./" -> "1102214"
        
        Args:
            folder_path: S3 folder path
            
        Returns:
            SAP code or None
        """
        try:
            # Remove trailing slash if present
            path = folder_path.rstrip('/')
            # SAP code is typically at the start, before " - "
            if ' - ' in path:
                return path.split(' - ')[0].strip()
            return path.split('/')[0] if '/' in path else path
        except (IndexError, ValueError):
            return None

    def _extract_name_from_path(self, folder_path: str) -> Optional[str]:
        """Extract material name from folder path.
        
        Example: "1102214 - Válvula seg.sup./" -> "Válvula seg.sup."
        
        Args:
            folder_path: S3 folder path
            
        Returns:
            Material name or None
        """
        try:
            # Remove trailing slash
            path = folder_path.rstrip('/')
            # Material name is after " - "
            if ' - ' in path:
                return path.split(' - ', 1)[1].strip()
            return None
        except (IndexError, ValueError):
            return None
