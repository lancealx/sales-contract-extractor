"""Firestore database models for document extraction system."""
from datetime import datetime
from enum import Enum
from typing import Optional, Dict, Any, List
from pydantic import BaseModel, Field, ConfigDict


class DocumentStatus(str, Enum):
    """Status of a document in the processing pipeline."""
    PENDING = "pending"
    UPLOADED = "uploaded"
    PROCESSING = "processing"
    PROCESSING_OCR = "processing_ocr"
    OCR_COMPLETE = "ocr_complete"
    EXTRACTING = "extracting"
    EXTRACTED = "extracted"
    COMPLETED = "completed"
    FAILED = "failed"


class ExtractionStatus(str, Enum):
    """Status of an extraction operation."""
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"


class BoundingBox(BaseModel):
    """Bounding box coordinates for source reference."""
    model_config = ConfigDict(populate_by_name=True)
    
    x: float = Field(description="X coordinate")
    y: float = Field(description="Y coordinate")
    width: float = Field(description="Width of the box")
    height: float = Field(description="Height of the box")
    
    def to_dict(self) -> Dict[str, float]:
        """Convert to dictionary for Firestore storage."""
        return {
            "x": self.x,
            "y": self.y,
            "width": self.width,
            "height": self.height,
        }


class Document(BaseModel):
    """Represents an uploaded document in the system."""
    model_config = ConfigDict(populate_by_name=True)
    
    id: Optional[str] = Field(default=None, description="Firestore document ID")
    filename: str = Field(description="Original filename")
    content_type: str = Field(description="MIME type of the document")
    storage_path: str = Field(description="Path in cloud storage")
    status: DocumentStatus = Field(default=DocumentStatus.UPLOADED, description="Processing status")
    file_size: Optional[int] = Field(default=None, description="File size in bytes")
    page_count: Optional[int] = Field(default=None, description="Number of pages")
    error_message: Optional[str] = Field(default=None, description="Error message if processing failed")
    created_at: datetime = Field(default_factory=datetime.utcnow, description="Upload timestamp")
    updated_at: datetime = Field(default_factory=datetime.utcnow, description="Last update timestamp")
    
    def to_firestore_dict(self) -> Dict[str, Any]:
        """Convert to Firestore-compatible dictionary."""
        result: Dict[str, Any] = {
            "filename": self.filename,
            "content_type": self.content_type,
            "storage_path": self.storage_path,
            "status": self.status.value,
            "file_size": self.file_size,
            "page_count": self.page_count,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }
        if self.error_message:
            result["error_message"] = self.error_message
        return result
    
    @classmethod
    def from_firestore_dict(cls, doc_id: str, data: Dict[str, Any]) -> "Document":
        """Create a Document from Firestore data."""
        return cls(
            id=doc_id,
            filename=data.get("filename", ""),
            content_type=data.get("content_type", ""),
            storage_path=data.get("storage_path", ""),
            status=DocumentStatus(data.get("status", "uploaded")),
            file_size=data.get("file_size"),
            page_count=data.get("page_count"),
            error_message=data.get("error_message"),
            created_at=data.get("created_at", datetime.utcnow()),
            updated_at=data.get("updated_at", datetime.utcnow()),
        )


class Extraction(BaseModel):
    """Represents an extraction operation for a document."""
    model_config = ConfigDict(populate_by_name=True)
    
    id: Optional[str] = Field(default=None, description="Firestore document ID")
    document_id: str = Field(description="Reference to the parent document")
    status: ExtractionStatus = Field(default=ExtractionStatus.PENDING, description="Extraction status")
    extracted_at: Optional[datetime] = Field(default=None, description="Completion timestamp")
    error_message: Optional[str] = Field(default=None, description="Error message if failed")
    confidence_scores: Dict[str, float] = Field(default_factory=dict, description="Confidence per field category")
    overall_confidence: float = Field(default=0.0, description="Overall extraction confidence")
    created_at: datetime = Field(default_factory=datetime.utcnow, description="Creation timestamp")
    updated_at: datetime = Field(default_factory=datetime.utcnow, description="Last update timestamp")
    
    def to_firestore_dict(self) -> Dict[str, Any]:
        """Convert to Firestore-compatible dictionary."""
        return {
            "document_id": self.document_id,
            "status": self.status.value,
            "extracted_at": self.extracted_at,
            "error_message": self.error_message,
            "confidence_scores": self.confidence_scores,
            "overall_confidence": self.overall_confidence,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }
    
    @classmethod
    def from_firestore_dict(cls, doc_id: str, data: Dict[str, Any]) -> "Extraction":
        """Create an Extraction from Firestore data."""
        return cls(
            id=doc_id,
            document_id=data.get("document_id", ""),
            status=ExtractionStatus(data.get("status", "pending")),
            extracted_at=data.get("extracted_at"),
            error_message=data.get("error_message"),
            confidence_scores=data.get("confidence_scores", {}),
            overall_confidence=data.get("overall_confidence", 0.0),
            created_at=data.get("created_at", datetime.utcnow()),
            updated_at=data.get("updated_at", datetime.utcnow()),
        )


class ExtractionField(BaseModel):
    """Represents a single extracted field value."""
    model_config = ConfigDict(populate_by_name=True)
    
    id: Optional[str] = Field(default=None, description="Firestore document ID")
    extraction_id: str = Field(description="Reference to the parent extraction")
    field_name: str = Field(description="Name of the field (e.g., 'buyer_name')")
    field_value: str = Field(description="Extracted value")
    original_value: Optional[str] = Field(default=None, description="Original extracted value before corrections")
    confidence: float = Field(default=0.0, ge=0.0, le=1.0, description="Confidence score")
    source_page: Optional[int] = Field(default=None, description="Page number in source document")
    source_bbox: Optional[BoundingBox] = Field(default=None, description="Bounding box in source")
    verified: bool = Field(default=False, description="Whether value was verified by human")
    verified_by: Optional[str] = Field(default=None, description="User who verified")
    verified_at: Optional[datetime] = Field(default=None, description="Verification timestamp")
    corrected_by: Optional[str] = Field(default=None, description="User who made correction")
    corrected_at: Optional[datetime] = Field(default=None, description="Correction timestamp")
    correction_notes: Optional[str] = Field(default=None, description="Notes about the correction")
    created_at: datetime = Field(default_factory=datetime.utcnow, description="Creation timestamp")
    updated_at: datetime = Field(default_factory=datetime.utcnow, description="Last update timestamp")
    
    def to_firestore_dict(self) -> Dict[str, Any]:
        """Convert to Firestore-compatible dictionary."""
        result: Dict[str, Any] = {
            "extraction_id": self.extraction_id,
            "field_name": self.field_name,
            "field_value": self.field_value,
            "confidence": self.confidence,
            "source_page": self.source_page,
            "verified": self.verified,
            "verified_by": self.verified_by,
            "verified_at": self.verified_at,
            "corrected_by": self.corrected_by,
            "corrected_at": self.corrected_at,
            "correction_notes": self.correction_notes,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }
        if self.original_value is not None:
            result["original_value"] = self.original_value
        if self.source_bbox:
            result["source_bbox"] = self.source_bbox.to_dict()
        return result
    
    @classmethod
    def from_firestore_dict(cls, doc_id: str, data: Dict[str, Any]) -> "ExtractionField":
        """Create an ExtractionField from Firestore data."""
        bbox_data = data.get("source_bbox")
        source_bbox = BoundingBox(**bbox_data) if bbox_data else None
        
        return cls(
            id=doc_id,
            extraction_id=data.get("extraction_id", ""),
            field_name=data.get("field_name", ""),
            field_value=data.get("field_value", ""),
            original_value=data.get("original_value"),
            confidence=data.get("confidence", 0.0),
            source_page=data.get("source_page"),
            source_bbox=source_bbox,
            verified=data.get("verified", False),
            verified_by=data.get("verified_by"),
            verified_at=data.get("verified_at"),
            corrected_by=data.get("corrected_by"),
            corrected_at=data.get("corrected_at"),
            correction_notes=data.get("correction_notes"),
            created_at=data.get("created_at", datetime.utcnow()),
            updated_at=data.get("updated_at", datetime.utcnow()),
        )


class DocumentWithExtraction(BaseModel):
    """Combined document with its extraction data."""
    model_config = ConfigDict(populate_by_name=True)
    
    document: Document
    extraction: Optional[Extraction] = None
    fields: List[ExtractionField] = Field(default_factory=list)


class OCRBlock(BaseModel):
    """A single text block extracted via OCR with bounding box."""
    model_config = ConfigDict(populate_by_name=True)
    
    text: str = Field(description="Extracted text content")
    bbox: BoundingBox = Field(description="Bounding box coordinates")
    confidence: float = Field(description="OCR confidence score (0-100)", ge=0.0, le=100.0)


class OCRPage(BaseModel):
    """OCR results for a single page."""
    model_config = ConfigDict(populate_by_name=True)
    
    page_number: int = Field(description="Page number (1-indexed)", ge=1)
    width: int = Field(description="Page width in pixels")
    height: int = Field(description="Page height in pixels")
    blocks: List[OCRBlock] = Field(default_factory=list, description="Text blocks on this page")


class OCROutput(BaseModel):
    """Complete OCR output for a document."""
    model_config = ConfigDict(populate_by_name=True)
    
    document_id: str = Field(description="Reference to the parent document")
    pages: List[OCRPage] = Field(default_factory=list, description="OCR results per page")
    total_pages: int = Field(description="Total number of pages processed")
    processed_at: datetime = Field(default_factory=lambda: datetime.now(datetime.now().astimezone().tzinfo), description="OCR processing timestamp")
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            "document_id": self.document_id,
            "total_pages": self.total_pages,
            "processed_at": self.processed_at.isoformat(),
            "pages": [
                {
                    "page_number": page.page_number,
                    "width": page.width,
                    "height": page.height,
                    "blocks": [
                        {
                            "text": block.text,
                            "confidence": block.confidence,
                            "bbox": block.bbox.to_dict(),
                        }
                        for block in page.blocks
                    ],
                }
                for page in self.pages
            ],
        }
