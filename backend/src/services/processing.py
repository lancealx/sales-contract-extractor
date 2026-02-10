"""Document processing service that orchestrates OCR and extraction pipeline."""
import structlog
from typing import Optional
from datetime import datetime, timezone
from pathlib import Path

from src.db.firestore_client import FirestoreClient
from src.models.document import Document, DocumentStatus, OCROutput
from src.ocr.service import OCRService
from src.extractor.service import ExtractionService

logger = structlog.get_logger()


class ProcessingService:
    """Service for orchestrating document processing pipeline."""
    
    def __init__(
        self,
        firestore_client: Optional[FirestoreClient] = None,
        ocr_service: Optional[OCRService] = None,
        extraction_service: Optional[ExtractionService] = None,
    ):
        """Initialize processing service.
        
        Args:
            firestore_client: Firestore client for document updates
            ocr_service: OCR service for text extraction
            extraction_service: Extraction service for field extraction
        """
        self.firestore = firestore_client or FirestoreClient()
        self.ocr_service = ocr_service or OCRService()
        self.extraction_service = extraction_service or ExtractionService()
        logger.info("processing_service_initialized")
    
    async def process_document(self, document_id: str) -> None:
        """Process a document through the full pipeline.
        
        Orchestrates: OCR -> Extraction -> Status updates
        
        Args:
            document_id: Document ID to process
        """
        logger.info("starting_document_processing", document_id=document_id)
        
        try:
            # Get document from Firestore
            document = self.firestore.get_document(document_id)
            if not document:
                raise ValueError(f"Document not found: {document_id}")
            
            # Validate document is ready for processing
            if document.status not in [DocumentStatus.PENDING, DocumentStatus.UPLOADED, DocumentStatus.OCR_COMPLETE]:
                raise ValueError(f"Document {document_id} has invalid status for processing: {document.status}")
            
            # Check if file exists
            pdf_path = Path(document.storage_path)
            if not pdf_path.exists():
                raise FileNotFoundError(f"PDF file not found: {pdf_path}")
            
            # Step 1: OCR Processing
            await self._run_ocr(document_id, str(pdf_path))
            
            # Step 2: Extraction
            await self._run_extraction(document_id)
            
            # Step 3: Mark as completed
            self._mark_completed(document_id)
            
            logger.info("document_processing_complete", document_id=document_id)
            
        except Exception as e:
            logger.error("document_processing_failed", document_id=document_id, error=str(e))
            self._mark_failed(document_id, str(e))
            raise
    
    async def _run_ocr(self, document_id: str, pdf_path: str) -> OCROutput:
        """Run OCR on the document.
        
        Args:
            document_id: Document ID
            pdf_path: Path to PDF file
            
        Returns:
            OCR output
        """
        logger.info("starting_ocr", document_id=document_id)
        
        # Update status to processing_ocr
        self.firestore.update_document_status(
            document_id,
            DocumentStatus.PROCESSING_OCR.value,
        )
        
        try:
            # Run OCR
            ocr_output = await self.ocr_service.process_document(document_id, pdf_path)
            
            # Status is updated to OCR_COMPLETE by OCRService
            logger.info("ocr_complete", document_id=document_id, pages=ocr_output.total_pages)
            return ocr_output
            
        except Exception as e:
            logger.error("ocr_failed", document_id=document_id, error=str(e))
            raise
    
    async def _run_extraction(self, document_id: str) -> None:
        """Run extraction on the OCR output.
        
        Args:
            document_id: Document ID
        """
        logger.info("starting_extraction", document_id=document_id)
        
        # Update status to extracting
        self.firestore.update_document_status(
            document_id,
            DocumentStatus.EXTRACTING.value,
        )
        
        try:
            # Get OCR results
            ocr_output = self.ocr_service.get_ocr_result(document_id)
            if not ocr_output:
                raise ValueError(f"OCR results not found for document: {document_id}")
            
            # Run extraction
            await self.extraction_service.extract_from_ocr(document_id, ocr_output)
            
            logger.info("extraction_complete", document_id=document_id)
            
        except Exception as e:
            logger.error("extraction_failed", document_id=document_id, error=str(e))
            raise
    
    def _mark_completed(self, document_id: str) -> None:
        """Mark document as completed.
        
        Args:
            document_id: Document ID
        """
        now = datetime.now(timezone.utc)
        updates = {
            "status": DocumentStatus.COMPLETED.value,
            "updated_at": now,
        }
        self.firestore.update_document_fields(document_id, updates)
        logger.info("document_marked_completed", document_id=document_id)
    
    def _mark_failed(self, document_id: str, error_message: str) -> None:
        """Mark document as failed.
        
        Args:
            document_id: Document ID
            error_message: Error message to store
        """
        now = datetime.now(timezone.utc)
        updates = {
            "status": DocumentStatus.FAILED.value,
            "error_message": error_message,
            "updated_at": now,
        }
        self.firestore.update_document_fields(document_id, updates)
        logger.info("document_marked_failed", document_id=document_id, error=error_message)
