"""API routes for document management."""
import json
import os
import shutil
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, List, Optional

from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, Query, UploadFile, status
from pydantic import BaseModel, Field

from src.db.firestore_client import FirestoreClient, get_firestore_client
from src.models.document import Document, DocumentStatus, Extraction, ExtractionField
from src.services.processing import ProcessingService

router = APIRouter(prefix="/v1/documents", tags=["documents"])

# Constants
MAX_FILE_SIZE = 50 * 1024 * 1024  # 50MB in bytes
ALLOWED_CONTENT_TYPES = {"application/pdf"}
UPLOAD_DIR = Path("/tmp/uploads")


class DocumentUploadResponse(BaseModel):
    """Response model for document upload."""
    document_id: str = Field(description="Unique document ID")
    filename: str = Field(description="Original filename")
    status: str = Field(description="Processing status")
    upload_timestamp: datetime = Field(description="Upload timestamp")
    file_size: int = Field(description="File size in bytes")


def validate_file_type(content_type: str) -> None:
    """Validate that the file type is allowed.
    
    Args:
        content_type: The content type of the uploaded file.
        
    Raises:
        HTTPException: If the file type is not allowed.
    """
    if content_type not in ALLOWED_CONTENT_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid file type: {content_type}. Only PDF files are allowed.",
        )


def validate_file_size(file_size: int) -> None:
    """Validate that the file size is within limits.
    
    Args:
        file_size: The size of the file in bytes.
        
    Raises:
        HTTPException: If the file size exceeds the maximum.
    """
    if file_size > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=f"File size {file_size} bytes exceeds maximum of {MAX_FILE_SIZE} bytes (50MB).",
        )


def save_uploaded_file(file: UploadFile, document_id: str) -> tuple[Path, int]:
    """Save the uploaded file to temporary storage.
    
    Args:
        file: The uploaded file.
        document_id: The unique document ID.
        
    Returns:
        Tuple of (storage_path, file_size).
        
    Raises:
        HTTPException: If there's an error saving the file.
    """
    # Create upload directory structure
    upload_path = UPLOAD_DIR / document_id
    upload_path.mkdir(parents=True, exist_ok=True)
    
    # Save file
    file_path = upload_path / f"{document_id}.pdf"
    
    try:
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
        
        file_size = file_path.stat().st_size
        return file_path, file_size
    except Exception as e:
        # Clean up on error
        if file_path.exists():
            file_path.unlink()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to save file: {str(e)}",
        )
    finally:
        file.file.close()


@router.post(
    "",
    response_model=DocumentUploadResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload a PDF document",
    description="Upload a PDF document for processing. File must be a PDF and under 50MB.",
)
async def upload_document(
    file: UploadFile = File(..., description="PDF file to upload"),
    db: FirestoreClient = Depends(get_firestore_client),
) -> dict[str, Any]:
    """Upload a PDF document.
    
    Args:
        file: The PDF file to upload.
        db: The Firestore client.
        
    Returns:
        Document upload response with document ID and metadata.
        
    Raises:
        HTTPException: If validation fails or there's an error.
    """
    # Validate file type
    validate_file_type(file.content_type or "")
    
    # Generate unique document ID
    document_id = str(uuid.uuid4())
    
    # Save file and get size
    storage_path, file_size = save_uploaded_file(file, document_id)
    
    # Validate file size after saving
    validate_file_size(file_size)
    
    # Create document record
    upload_timestamp = datetime.now(timezone.utc)
    document = Document(
        id=document_id,
        filename=file.filename or f"{document_id}.pdf",
        content_type="application/pdf",
        storage_path=str(storage_path),
        status=DocumentStatus.PENDING,
        file_size=file_size,
        created_at=upload_timestamp,
        updated_at=upload_timestamp,
    )
    
    # Save to Firestore
    try:
        db.create_document(document)
    except Exception as e:
        # Clean up file if DB save fails
        shutil.rmtree(UPLOAD_DIR / document_id, ignore_errors=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to create document record: {str(e)}",
        )
    
    return {
        "document_id": document_id,
        "filename": document.filename,
        "status": document.status,
        "upload_timestamp": upload_timestamp,
        "file_size": file_size,
    }


# Processing endpoints

class ProcessDocumentResponse(BaseModel):
    """Response model for document processing request."""
    document_id: str = Field(description="Document ID")
    status: str = Field(description="Current processing status")
    message: str = Field(description="Status message")


class DocumentStatusResponse(BaseModel):
    """Response model for document status."""
    document_id: str = Field(description="Document ID")
    status: str = Field(description="Current processing status")
    filename: str = Field(description="Original filename")
    created_at: datetime = Field(description="Upload timestamp")
    updated_at: datetime = Field(description="Last update timestamp")
    error_message: Optional[str] = Field(default=None, description="Error message if failed")


@router.post(
    "/{document_id}/process",
    response_model=ProcessDocumentResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Process a document",
    description="Trigger async processing of a document through OCR and extraction pipeline.",
)
async def process_document(
    document_id: str,
    background_tasks: BackgroundTasks,
    db: FirestoreClient = Depends(get_firestore_client),
) -> dict[str, Any]:
    """Trigger document processing.
    
    Args:
        document_id: Document ID to process
        background_tasks: FastAPI background tasks
        db: The Firestore client
        
    Returns:
        Processing initiation response
        
    Raises:
        HTTPException: If document not found or invalid status
    """
    # Get document
    document = db.get_document(document_id)
    if not document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Document not found: {document_id}",
        )
    
    # Validate document can be processed
    valid_statuses = [
        DocumentStatus.PENDING,
        DocumentStatus.UPLOADED,
        DocumentStatus.FAILED,  # Allow retry of failed documents
    ]
    if document.status not in valid_statuses and document.status != DocumentStatus.OCR_COMPLETE:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Document has invalid status for processing: {document.status}. "
                   f"Valid statuses: pending, uploaded, failed, ocr_complete",
        )
    
    # Add processing task to background
    processing_service = ProcessingService(firestore_client=db)
    background_tasks.add_task(processing_service.process_document, document_id)
    
    return {
        "document_id": document_id,
        "status": DocumentStatus.PROCESSING_OCR if document.status != DocumentStatus.OCR_COMPLETE else DocumentStatus.EXTRACTING,
        "message": "Document processing started",
    }


@router.get(
    "/{document_id}/status",
    response_model=DocumentStatusResponse,
    status_code=status.HTTP_200_OK,
    summary="Get document status",
    description="Get the current processing status of a document.",
)
async def get_document_status(
    document_id: str,
    db: FirestoreClient = Depends(get_firestore_client),
) -> dict[str, Any]:
    """Get document processing status.
    
    Args:
        document_id: Document ID to check
        db: The Firestore client
        
    Returns:
        Document status response
        
    Raises:
        HTTPException: If document not found
    """
    # Get document
    document = db.get_document(document_id)
    if not document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Document not found: {document_id}",
        )
    
    return {
        "document_id": document_id,
        "status": document.status,
        "filename": document.filename,
        "created_at": document.created_at,
        "updated_at": document.updated_at,
        "error_message": document.error_message,
    }


# List and detail endpoints

class DocumentListItem(BaseModel):
    """Document item in list response."""
    document_id: str = Field(description="Unique document ID")
    filename: str = Field(description="Original filename")
    status: str = Field(description="Processing status")
    file_size: Optional[int] = Field(default=None, description="File size in bytes")
    page_count: Optional[int] = Field(default=None, description="Number of pages")
    created_at: datetime = Field(description="Upload timestamp")
    updated_at: datetime = Field(description="Last update timestamp")


class DocumentListResponse(BaseModel):
    """Paginated list of documents."""
    items: List[DocumentListItem] = Field(description="List of documents")
    total: int = Field(description="Total number of documents matching filter")
    page: int = Field(description="Current page number")
    page_size: int = Field(description="Items per page")


class DocumentDetailResponse(BaseModel):
    """Full document details response."""
    document_id: str = Field(description="Unique document ID")
    filename: str = Field(description="Original filename")
    content_type: str = Field(description="MIME type of the document")
    status: str = Field(description="Processing status")
    file_size: Optional[int] = Field(default=None, description="File size in bytes")
    page_count: Optional[int] = Field(default=None, description="Number of pages")
    error_message: Optional[str] = Field(default=None, description="Error message if failed")
    created_at: datetime = Field(description="Upload timestamp")
    updated_at: datetime = Field(description="Last update timestamp")


class ExtractionFieldResponse(BaseModel):
    """Extraction field with source mapping."""
    field_name: str = Field(description="Name of the field")
    field_value: str = Field(description="Extracted value")
    confidence: float = Field(description="Confidence score (0-1)")
    source_page: Optional[int] = Field(default=None, description="Page number in source document")
    source_bbox: Optional[dict[str, float]] = Field(default=None, description="Bounding box coordinates")
    verified: bool = Field(default=False, description="Whether value was verified")
    verified_by: Optional[str] = Field(default=None, description="User who verified")
    verified_at: Optional[datetime] = Field(default=None, description="Verification timestamp")


class DocumentExtractionResponse(BaseModel):
    """Full extraction response for a document."""
    document_id: str = Field(description="Document ID")
    extraction_id: Optional[str] = Field(default=None, description="Extraction ID")
    status: str = Field(description="Extraction status")
    overall_confidence: float = Field(default=0.0, description="Overall confidence score")
    confidence_scores: dict[str, float] = Field(default_factory=dict, description="Confidence per category")
    extracted_at: Optional[datetime] = Field(default=None, description="Extraction completion timestamp")
    fields: List[ExtractionFieldResponse] = Field(default_factory=list, description="Extracted fields")


@router.get(
    "",
    response_model=DocumentListResponse,
    status_code=status.HTTP_200_OK,
    summary="List documents",
    description="Get a paginated list of documents with optional status filtering.",
)
async def list_documents(
    page: int = 1,
    page_size: int = 20,
    status_filter: Optional[str] = Query(default=None, alias="status"),
    db: FirestoreClient = Depends(get_firestore_client),
) -> dict[str, Any]:
    """List documents with pagination and optional status filter.
    
    Args:
        page: Page number (1-indexed)
        page_size: Number of items per page (default 20, max 100)
        status_filter: Optional filter by document status
        db: The Firestore client
        
    Returns:
        Paginated list of documents
    """
    # Validate pagination parameters
    if page < 1:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Page number must be >= 1",
        )
    if page_size < 1 or page_size > 100:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Page size must be between 1 and 100",
        )
    
    # Calculate offset
    offset = (page - 1) * page_size
    
    # Get total count
    total = db.count_documents(status=status_filter)
    
    # Get paginated documents
    documents = db.list_documents(status=status_filter, limit=page_size, offset=offset)
    
    # Build response items
    items = [
        DocumentListItem(
            document_id=doc.id or "",
            filename=doc.filename,
            status=doc.status,
            file_size=doc.file_size,
            page_count=doc.page_count,
            created_at=doc.created_at,
            updated_at=doc.updated_at,
        )
        for doc in documents
    ]
    
    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.get(
    "/{document_id}",
    response_model=DocumentDetailResponse,
    status_code=status.HTTP_200_OK,
    summary="Get document details",
    description="Get detailed information about a specific document.",
)
async def get_document_detail(
    document_id: str,
    db: FirestoreClient = Depends(get_firestore_client),
) -> dict[str, Any]:
    """Get document details.
    
    Args:
        document_id: Document ID to retrieve
        db: The Firestore client
        
    Returns:
        Document detail response
        
    Raises:
        HTTPException: If document not found
    """
    # Get document
    document = db.get_document(document_id)
    if not document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Document not found: {document_id}",
        )
    
    return {
        "document_id": document_id,
        "filename": document.filename,
        "content_type": document.content_type,
        "status": document.status,
        "file_size": document.file_size,
        "page_count": document.page_count,
        "error_message": document.error_message,
        "created_at": document.created_at,
        "updated_at": document.updated_at,
    }


@router.get(
    "/{document_id}/extraction",
    response_model=DocumentExtractionResponse,
    status_code=status.HTTP_200_OK,
    summary="Get document extraction",
    description="Get the full extraction data with all fields and source mappings for a document.",
)
async def get_document_extraction(
    document_id: str,
    db: FirestoreClient = Depends(get_firestore_client),
) -> dict[str, Any]:
    """Get document extraction with all fields and source mappings.
    
    Args:
        document_id: Document ID to retrieve extraction for
        db: The Firestore client
        
    Returns:
        Document extraction response with fields
        
    Raises:
        HTTPException: If document not found
    """
    # Verify document exists
    document = db.get_document(document_id)
    if not document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Document not found: {document_id}",
        )
    
    # Get extraction for document
    extraction = db.get_extraction_by_document(document_id)
    
    if not extraction:
        # Return empty extraction response
        return {
            "document_id": document_id,
            "extraction_id": None,
            "status": "pending",
            "overall_confidence": 0.0,
            "confidence_scores": {},
            "extracted_at": None,
            "fields": [],
        }
    
    # Get extraction fields
    fields = db.list_extraction_fields(extraction.id or "")
    
    # Build field responses
    field_responses = [
        ExtractionFieldResponse(
            field_name=field.field_name,
            field_value=field.field_value,
            confidence=field.confidence,
            source_page=field.source_page,
            source_bbox=field.source_bbox.to_dict() if field.source_bbox else None,
            verified=field.verified,
            verified_by=field.verified_by,
            verified_at=field.verified_at,
        )
        for field in fields
    ]
    
    return {
        "document_id": document_id,
        "extraction_id": extraction.id,
        "status": extraction.status,
        "overall_confidence": extraction.overall_confidence,
        "confidence_scores": extraction.confidence_scores,
        "extracted_at": extraction.extracted_at,
        "fields": field_responses,
    }


# Export endpoints
import csv
import io
from fastapi.responses import StreamingResponse


@router.get(
    "/{document_id}/export/json",
    status_code=status.HTTP_200_OK,
    summary="Export extraction as JSON",
    description="Download the full extraction data as a JSON file with metadata, fields, source mappings, and audit trail.",
)
async def export_extraction_json(
    document_id: str,
    db: FirestoreClient = Depends(get_firestore_client),
) -> StreamingResponse:
    """Export extraction data as JSON file.
    
    Args:
        document_id: Document ID to export
        db: The Firestore client
        
    Returns:
        JSON file download response
        
    Raises:
        HTTPException: If document or extraction not found
    """
    # Verify document exists
    document = db.get_document(document_id)
    if not document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Document not found: {document_id}",
        )
    
    # Get extraction for document
    extraction = db.get_extraction_by_document(document_id)
    if not extraction:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No extraction found for document: {document_id}",
        )
    
    # Get extraction fields
    fields = db.list_extraction_fields(extraction.id or "")
    
    # Build complete export data
    export_data = {
        "export_metadata": {
            "document_id": document_id,
            "filename": document.filename,
            "exported_at": datetime.now(timezone.utc).isoformat(),
            "export_format": "json",
        },
        "document": {
            "document_id": document_id,
            "filename": document.filename,
            "content_type": document.content_type,
            "file_size": document.file_size,
            "page_count": document.page_count,
            "created_at": document.created_at.isoformat() if document.created_at else None,
            "updated_at": document.updated_at.isoformat() if document.updated_at else None,
        },
        "extraction": {
            "extraction_id": extraction.id,
            "status": extraction.status,
            "overall_confidence": extraction.overall_confidence,
            "confidence_scores": extraction.confidence_scores,
            "extracted_at": extraction.extracted_at.isoformat() if extraction.extracted_at else None,
            "created_at": extraction.created_at.isoformat() if extraction.created_at else None,
            "updated_at": extraction.updated_at.isoformat() if extraction.updated_at else None,
        },
        "fields": [
            {
                "field_name": field.field_name,
                "field_value": field.field_value,
                "original_value": field.original_value,
                "confidence": field.confidence,
                "source_page": field.source_page,
                "source_bbox": field.source_bbox.to_dict() if field.source_bbox else None,
                "verified": field.verified,
                "verified_by": field.verified_by,
                "verified_at": field.verified_at.isoformat() if field.verified_at else None,
                "corrected_by": field.corrected_by,
                "corrected_at": field.corrected_at.isoformat() if field.corrected_at else None,
                "correction_notes": field.correction_notes,
            }
            for field in fields
        ],
        "audit_trail": {
            "total_fields": len(fields),
            "verified_fields": sum(1 for f in fields if f.verified),
            "corrected_fields": sum(1 for f in fields if f.corrected_by),
            "corrections": [
                {
                    "field_name": field.field_name,
                    "original_value": field.original_value,
                    "corrected_value": field.field_value,
                    "corrected_by": field.corrected_by,
                    "corrected_at": field.corrected_at.isoformat() if field.corrected_at else None,
                    "notes": field.correction_notes,
                }
                for field in fields
                if field.corrected_by
            ],
        },
    }
    
    # Create JSON response
    json_content = json.dumps(export_data, indent=2, default=str)
    filename = f"extraction_{document_id}_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.json"
    
    return StreamingResponse(
        io.BytesIO(json_content.encode('utf-8')),
        media_type="application/json",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


@router.get(
    "/{document_id}/export/csv",
    status_code=status.HTTP_200_OK,
    summary="Export extraction as CSV",
    description="Download the extraction data as a CSV file with field names as headers and values in rows.",
)
async def export_extraction_csv(
    document_id: str,
    db: FirestoreClient = Depends(get_firestore_client),
) -> StreamingResponse:
    """Export extraction data as CSV file.
    
    Args:
        document_id: Document ID to export
        db: The Firestore client
        
    Returns:
        CSV file download response
        
    Raises:
        HTTPException: If document or extraction not found
    """
    # Verify document exists
    document = db.get_document(document_id)
    if not document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Document not found: {document_id}",
        )
    
    # Get extraction for document
    extraction = db.get_extraction_by_document(document_id)
    if not extraction:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No extraction found for document: {document_id}",
        )
    
    # Get extraction fields
    fields = db.list_extraction_fields(extraction.id or "")
    
    # Sort fields by name for consistent output
    fields_sorted = sorted(fields, key=lambda f: f.field_name)
    
    # Create CSV in memory
    output = io.StringIO()
    writer = csv.writer(output)
    
    # Write metadata header
    writer.writerow(["# Document Export"])
    writer.writerow(["# Document ID:", document_id])
    writer.writerow(["# Filename:", document.filename])
    writer.writerow(["# Export Date:", datetime.now(timezone.utc).isoformat()])
    writer.writerow(["# Overall Confidence:", f"{extraction.overall_confidence:.2%}"])
    writer.writerow([])
    
    # Write headers - field names
    headers = ["field_name", "field_value", "confidence", "verified", "source_page", "corrected_by"]
    writer.writerow(headers)
    
    # Write data rows
    for field in fields_sorted:
        writer.writerow([
            field.field_name,
            field.field_value,
            f"{field.confidence:.2%}",
            "Yes" if field.verified else "No",
            field.source_page if field.source_page else "",
            field.corrected_by if field.corrected_by else "",
        ])
    
    writer.writerow([])
    writer.writerow(["# Audit Trail"])
    writer.writerow(["# Total Fields:", len(fields)])
    writer.writerow(["# Verified Fields:", sum(1 for f in fields if f.verified)])
    writer.writerow(["# Corrected Fields:", sum(1 for f in fields if f.corrected_by)])
    
    # Get CSV content
    csv_content = output.getvalue()
    output.close()
    
    filename = f"extraction_{document_id}_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.csv"
    
    return StreamingResponse(
        io.BytesIO(csv_content.encode('utf-8')),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )
