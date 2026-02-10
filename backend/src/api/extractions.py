"""API routes for extraction management and corrections."""
from datetime import datetime
from typing import Any, List, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field, field_validator

from src.db.firestore_client import FirestoreClient, get_firestore_client
from src.models.document import ExtractionField

router = APIRouter(prefix="/v1/extractions", tags=["extractions"])


# Request/Response models

class FieldUpdateRequest(BaseModel):
    """Request to update a single extraction field."""
    value: str = Field(description="New field value")
    corrected_by: str = Field(description="User ID making the correction")
    notes: Optional[str] = Field(default=None, description="Optional correction notes")
    is_verified: bool = Field(default=True, description="Mark field as verified")


class BatchFieldUpdateItem(BaseModel):
    """Single field update in a batch request."""
    field_name: str = Field(description="Name of the field to update")
    value: str = Field(description="New field value")
    notes: Optional[str] = Field(default=None, description="Optional correction notes")


class BatchFieldUpdateRequest(BaseModel):
    """Request to update multiple extraction fields in batch."""
    corrected_by: str = Field(description="User ID making the corrections")
    fields: List[BatchFieldUpdateItem] = Field(description="List of fields to update")
    is_verified: bool = Field(default=True, description="Mark fields as verified")

    @field_validator("fields")
    @classmethod
    def validate_fields_not_empty(cls, v: List[BatchFieldUpdateItem]) -> List[BatchFieldUpdateItem]:
        """Ensure fields list is not empty."""
        if not v:
            raise ValueError("At least one field must be provided for batch update")
        return v


class FieldUpdateResponse(BaseModel):
    """Response after updating an extraction field."""
    field_id: str = Field(description="Field ID")
    field_name: str = Field(description="Field name")
    field_value: str = Field(description="Current field value")
    original_value: Optional[str] = Field(default=None, description="Original extracted value")
    confidence: float = Field(description="Extraction confidence")
    verified: bool = Field(description="Whether field is verified")
    verified_by: Optional[str] = Field(default=None, description="User who verified")
    verified_at: Optional[datetime] = Field(default=None, description="Verification timestamp")
    corrected_by: Optional[str] = Field(default=None, description="User who made correction")
    corrected_at: Optional[datetime] = Field(default=None, description="Correction timestamp")
    correction_notes: Optional[str] = Field(default=None, description="Correction notes")


class BatchFieldUpdateResponse(BaseModel):
    """Response after batch updating extraction fields."""
    updated_count: int = Field(description="Number of fields updated")
    fields: List[FieldUpdateResponse] = Field(description="Updated field details")


class ErrorResponse(BaseModel):
    """Error response model."""
    detail: str = Field(description="Error message")


# Endpoints

# NOTE: Batch endpoint must be defined BEFORE single field endpoint
# because FastAPI matches routes in order, and {field_name} would match "batch"

@router.patch(
    "/{extraction_id}/fields/batch",
    response_model=BatchFieldUpdateResponse,
    status_code=status.HTTP_200_OK,
    summary="Batch update extraction fields",
    description="Update multiple extraction fields in a single request for efficiency.",
    responses={
        404: {"model": ErrorResponse, "description": "Extraction or fields not found"},
        400: {"model": ErrorResponse, "description": "Invalid batch update request"},
    },
)
async def batch_update_extraction_fields(
    extraction_id: str,
    request: BatchFieldUpdateRequest,
    db: FirestoreClient = Depends(get_firestore_client),
) -> dict[str, Any]:
    """Batch update multiple extraction fields.
    
    Args:
        extraction_id: The extraction ID
        request: Batch update request with fields to update
        db: The Firestore client
        
    Returns:
        Updated field details for all updated fields
        
    Raises:
        HTTPException: If extraction not found or fields invalid
    """
    # Validate extraction exists
    extraction = db.get_extraction(extraction_id)
    if not extraction:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Extraction not found: {extraction_id}",
        )
    
    # Build list of updates
    updates: List[dict[str, Any]] = []
    required_fields = ["purchase_price", "buyer_name", "seller_name", "address"]
    
    for item in request.fields:
        # Validate required fields
        if item.field_name in required_fields and not item.value.strip():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Value cannot be empty for required field: {item.field_name}",
            )
        
        # Find the field by name
        field = db.get_extraction_field_by_name(extraction_id, item.field_name)
        if not field:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Field not found: {item.field_name}",
            )
        
        updates.append({
            "field_id": field.id or "",
            "new_value": item.value,
            "corrected_by": request.corrected_by,
            "notes": item.notes,
            "is_verified": request.is_verified,
        })
    
    # Batch update fields
    try:
        updated_fields = db.batch_update_extraction_fields(updates)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e),
        )
    
    return {
        "updated_count": len(updated_fields),
        "fields": [_field_to_response(f) for f in updated_fields],
    }


@router.patch(
    "/{extraction_id}/fields/{field_name}",
    response_model=FieldUpdateResponse,
    status_code=status.HTTP_200_OK,
    summary="Update a single extraction field",
    description="Update the value of a specific extraction field with correction tracking and audit trail.",
    responses={
        404: {"model": ErrorResponse, "description": "Extraction or field not found"},
        400: {"model": ErrorResponse, "description": "Invalid update request"},
    },
)
async def update_extraction_field(
    extraction_id: str,
    field_name: str,
    request: FieldUpdateRequest,
    db: FirestoreClient = Depends(get_firestore_client),
) -> dict[str, Any]:
    """Update a single extraction field value.
    
    Args:
        extraction_id: The extraction ID
        field_name: The field name to update
        request: Update request with new value and correction metadata
        db: The Firestore client
        
    Returns:
        Updated field details with audit trail
        
    Raises:
        HTTPException: If extraction or field not found
    """
    # Validate extraction exists
    extraction = db.get_extraction(extraction_id)
    if not extraction:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Extraction not found: {extraction_id}",
        )
    
    # Find the field by name
    field = db.get_extraction_field_by_name(extraction_id, field_name)
    if not field:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Field not found: {field_name}",
        )
    
    # Validate value is not empty if field is required
    # Consider price and name fields as required
    required_fields = ["purchase_price", "buyer_name", "seller_name", "address"]
    if field_name in required_fields and not request.value.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Value cannot be empty for required field: {field_name}",
        )
    
    # Update the field with correction tracking
    try:
        updated_field = db.update_extraction_field_correction(
            field_id=field.id or "",
            new_value=request.value,
            corrected_by=request.corrected_by,
            notes=request.notes,
            is_verified=request.is_verified,
        )
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e),
        )
    
    return _field_to_response(updated_field)


def _field_to_response(field: ExtractionField) -> dict[str, Any]:
    """Convert ExtractionField to response dictionary."""
    return {
        "field_id": field.id or "",
        "field_name": field.field_name,
        "field_value": field.field_value,
        "original_value": field.original_value,
        "confidence": field.confidence,
        "verified": field.verified,
        "verified_by": field.verified_by,
        "verified_at": field.verified_at,
        "corrected_by": field.corrected_by,
        "corrected_at": field.corrected_at,
        "correction_notes": field.correction_notes,
    }
