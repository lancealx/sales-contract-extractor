"""API routes for document management."""
import os
import shutil
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from pydantic import BaseModel, Field

from src.db.firestore_client import FirestoreClient, get_firestore_client
from src.models.document import Document, DocumentStatus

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
