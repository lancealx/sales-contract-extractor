"""OCR service for processing documents and managing OCR results."""
import json
import os
from datetime import datetime
from pathlib import Path
from typing import Optional
import structlog

from src.ocr.processor import OCRProcessor
from src.models.document import OCROutput, DocumentStatus
from src.db.firestore_client import FirestoreClient, get_firestore_client

logger = structlog.get_logger()


class OCRService:
    """Service for OCR processing with persistence and status tracking."""
    
    DEFAULT_TEMP_DIR = "/tmp/ocr"
    
    def __init__(
        self,
        temp_dir: Optional[str] = None,
        firestore_client: Optional[FirestoreClient] = None,
        processor: Optional[OCRProcessor] = None,
    ):
        """Initialize OCR service.
        
        Args:
            temp_dir: Directory for storing OCR output files
            firestore_client: Firestore client for document updates
            processor: OCR processor instance
        """
        self.temp_dir = Path(temp_dir or self.DEFAULT_TEMP_DIR)
        self.temp_dir.mkdir(parents=True, exist_ok=True)
        
        self.firestore = firestore_client or get_firestore_client()
        self.processor = processor or OCRProcessor()
        
        logger.info("ocr_service_initialized", temp_dir=str(self.temp_dir))
    
    async def process_document(self, document_id: str, pdf_path: str) -> OCROutput:
        """Process a PDF document with OCR.
        
        Args:
            document_id: Document ID
            pdf_path: Path to the PDF file
            
        Returns:
            OCROutput with extracted text and bounding boxes
        """
        logger.info("processing_document", document_id=document_id, pdf_path=pdf_path)
        
        # Read PDF file
        with open(pdf_path, "rb") as f:
            pdf_bytes = f.read()
        
        # Run OCR
        ocr_output = await self.processor.process_pdf(pdf_bytes, document_id)
        
        # Save OCR results
        output_path = self._save_ocr_result(ocr_output)
        logger.info("ocr_result_saved", document_id=document_id, path=output_path)
        
        # Update document status
        self._update_document_status(document_id)
        
        return ocr_output
    
    def _save_ocr_result(self, ocr_output: OCROutput) -> str:
        """Save OCR output to JSON file.
        
        Args:
            ocr_output: OCR results to save
            
        Returns:
            Path to saved file
        """
        filename = f"{ocr_output.document_id}_ocr.json"
        output_path = self.temp_dir / filename
        
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(ocr_output.to_dict(), f, indent=2, ensure_ascii=False)
        
        return str(output_path)
    
    def _update_document_status(self, document_id: str) -> None:
        """Update document status to OCR_COMPLETE.
        
        Args:
            document_id: Document ID to update
        """
        try:
            self.firestore.update_document_status(
                document_id,
                DocumentStatus.OCR_COMPLETE.value,
            )
            logger.info("document_status_updated", document_id=document_id, status="ocr_complete")
        except Exception as e:
            logger.error("failed_to_update_document_status", document_id=document_id, error=str(e))
            raise
    
    def get_ocr_result(self, document_id: str) -> Optional[OCROutput]:
        """Retrieve previously saved OCR result.
        
        Args:
            document_id: Document ID
            
        Returns:
            OCROutput if found, None otherwise
        """
        filename = f"{document_id}_ocr.json"
        output_path = self.temp_dir / filename
        
        if not output_path.exists():
            return None
        
        with open(output_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        
        # Reconstruct OCROutput from JSON
        from src.models.document import OCRPage, OCRBlock, BoundingBox
        
        pages = []
        for page_data in data.get("pages", []):
            blocks = []
            for block_data in page_data.get("blocks", []):
                bbox_data = block_data["bbox"]
                bbox = BoundingBox(
                    x=bbox_data["x"],
                    y=bbox_data["y"],
                    width=bbox_data["width"],
                    height=bbox_data["height"],
                )
                block = OCRBlock(
                    text=block_data["text"],
                    bbox=bbox,
                    confidence=block_data["confidence"],
                )
                blocks.append(block)
            
            page = OCRPage(
                page_number=page_data["page_number"],
                width=page_data["width"],
                height=page_data["height"],
                blocks=blocks,
            )
            pages.append(page)
        
        return OCROutput(
            document_id=data["document_id"],
            pages=pages,
            total_pages=data["total_pages"],
            processed_at=datetime.fromisoformat(data["processed_at"]),
        )
    
    def delete_ocr_result(self, document_id: str) -> bool:
        """Delete saved OCR result file.
        
        Args:
            document_id: Document ID
            
        Returns:
            True if file was deleted, False if it didn't exist
        """
        filename = f"{document_id}_ocr.json"
        output_path = self.temp_dir / filename
        
        if output_path.exists():
            output_path.unlink()
            logger.info("ocr_result_deleted", document_id=document_id)
            return True
        
        return False
