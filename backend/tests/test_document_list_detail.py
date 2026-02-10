"""Tests for document list and detail API endpoints."""
import uuid
from datetime import datetime, timezone
from typing import Generator
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from src.api.documents import get_firestore_client
from src.db.firestore_client import FirestoreClient
from src.main import app
from src.models.document import (
    BoundingBox,
    Document,
    DocumentStatus,
    Extraction,
    ExtractionField,
    ExtractionStatus,
)


# Create test client
client = TestClient(app)


@pytest.fixture
def mock_db():
    """Mock the Firestore database dependency."""
    mock_client = MagicMock(spec=FirestoreClient)
    
    # Override the dependency
    original_override = app.dependency_overrides.get(get_firestore_client)
    app.dependency_overrides[get_firestore_client] = lambda: mock_client
    
    yield mock_client
    
    # Restore original override
    if original_override:
        app.dependency_overrides[get_firestore_client] = original_override
    else:
        del app.dependency_overrides[get_firestore_client]


class TestListDocumentsEndpoint:
    """Tests for GET /api/v1/documents endpoint."""
    
    def test_list_documents_success(self, mock_db: MagicMock) -> None:
        """Test successful document list retrieval."""
        # Arrange
        doc1 = Document(
            id="doc-1",
            filename="contract1.pdf",
            content_type="application/pdf",
            storage_path="/tmp/doc-1.pdf",
            status=DocumentStatus.COMPLETED,
            file_size=1024,
            page_count=5,
            created_at=datetime(2025, 1, 1, 10, 0, 0, tzinfo=timezone.utc),
            updated_at=datetime(2025, 1, 1, 10, 5, 0, tzinfo=timezone.utc),
        )
        doc2 = Document(
            id="doc-2",
            filename="contract2.pdf",
            content_type="application/pdf",
            storage_path="/tmp/doc-2.pdf",
            status=DocumentStatus.PENDING,
            file_size=2048,
            page_count=3,
            created_at=datetime(2025, 1, 2, 10, 0, 0, tzinfo=timezone.utc),
            updated_at=datetime(2025, 1, 2, 10, 5, 0, tzinfo=timezone.utc),
        )
        
        mock_db.count_documents.return_value = 2
        mock_db.list_documents.return_value = [doc2, doc1]  # Ordered by created_at desc
        
        # Act
        response = client.get("/api/v1/documents")
        
        # Assert
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 2
        assert data["page"] == 1
        assert data["page_size"] == 20
        assert len(data["items"]) == 2
        
        # Check first item (most recent)
        assert data["items"][0]["document_id"] == "doc-2"
        assert data["items"][0]["filename"] == "contract2.pdf"
        assert data["items"][0]["status"] == "pending"
        
        # Check second item
        assert data["items"][1]["document_id"] == "doc-1"
        assert data["items"][1]["filename"] == "contract1.pdf"
        assert data["items"][1]["status"] == "completed"
    
    def test_list_documents_empty(self, mock_db: MagicMock) -> None:
        """Test empty document list."""
        mock_db.count_documents.return_value = 0
        mock_db.list_documents.return_value = []
        
        response = client.get("/api/v1/documents")
        
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 0
        assert data["items"] == []
    
    def test_list_documents_with_status_filter(self, mock_db: MagicMock) -> None:
        """Test document list with status filter."""
        doc = Document(
            id="doc-1",
            filename="contract1.pdf",
            content_type="application/pdf",
            storage_path="/tmp/doc-1.pdf",
            status=DocumentStatus.COMPLETED,
            file_size=1024,
            created_at=datetime(2025, 1, 1, 10, 0, 0, tzinfo=timezone.utc),
            updated_at=datetime(2025, 1, 1, 10, 5, 0, tzinfo=timezone.utc),
        )
        
        mock_db.count_documents.return_value = 1
        mock_db.list_documents.return_value = [doc]
        
        response = client.get("/api/v1/documents?status=completed")
        
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 1
        assert len(data["items"]) == 1
        
        # Verify filter was passed to client
        mock_db.list_documents.assert_called_once_with(
            status="completed", limit=20, offset=0
        )
    
    def test_list_documents_pagination(self, mock_db: MagicMock) -> None:
        """Test document list pagination."""
        doc = Document(
            id="doc-3",
            filename="contract3.pdf",
            content_type="application/pdf",
            storage_path="/tmp/doc-3.pdf",
            status=DocumentStatus.COMPLETED,
            created_at=datetime(2025, 1, 3, 10, 0, 0, tzinfo=timezone.utc),
            updated_at=datetime(2025, 1, 3, 10, 5, 0, tzinfo=timezone.utc),
        )
        
        mock_db.count_documents.return_value = 10
        mock_db.list_documents.return_value = [doc]
        
        response = client.get("/api/v1/documents?page=2&page_size=5")
        
        assert response.status_code == 200
        data = response.json()
        assert data["page"] == 2
        assert data["page_size"] == 5
        
        # Verify pagination was passed to client
        mock_db.list_documents.assert_called_once_with(
            status=None, limit=5, offset=5  # page 2 with size 5 = offset 5
        )
    
    def test_list_documents_invalid_page(self, mock_db: MagicMock) -> None:
        """Test validation of invalid page number."""
        response = client.get("/api/v1/documents?page=0")
        
        assert response.status_code == 400
        assert "Page number must be >= 1" in response.json()["detail"]
    
    def test_list_documents_invalid_page_size_too_small(self, mock_db: MagicMock) -> None:
        """Test validation of page size too small."""
        response = client.get("/api/v1/documents?page_size=0")
        
        assert response.status_code == 400
        assert "Page size must be between 1 and 100" in response.json()["detail"]
    
    def test_list_documents_invalid_page_size_too_large(self, mock_db: MagicMock) -> None:
        """Test validation of page size too large."""
        response = client.get("/api/v1/documents?page_size=101")
        
        assert response.status_code == 400
        assert "Page size must be between 1 and 100" in response.json()["detail"]


class TestGetDocumentDetailEndpoint:
    """Tests for GET /api/v1/documents/{document_id} endpoint."""
    
    def test_get_document_detail_success(self, mock_db: MagicMock) -> None:
        """Test successful document detail retrieval."""
        doc = Document(
            id="doc-123",
            filename="contract.pdf",
            content_type="application/pdf",
            storage_path="/tmp/doc-123.pdf",
            status=DocumentStatus.COMPLETED,
            file_size=1024,
            page_count=5,
            error_message=None,
            created_at=datetime(2025, 1, 1, 10, 0, 0, tzinfo=timezone.utc),
            updated_at=datetime(2025, 1, 1, 10, 5, 0, tzinfo=timezone.utc),
        )
        
        mock_db.get_document.return_value = doc
        
        response = client.get("/api/v1/documents/doc-123")
        
        assert response.status_code == 200
        data = response.json()
        assert data["document_id"] == "doc-123"
        assert data["filename"] == "contract.pdf"
        assert data["content_type"] == "application/pdf"
        assert data["status"] == "completed"
        assert data["file_size"] == 1024
        assert data["page_count"] == 5
        assert data["error_message"] is None
    
    def test_get_document_detail_with_error(self, mock_db: MagicMock) -> None:
        """Test document detail with error message."""
        doc = Document(
            id="doc-123",
            filename="contract.pdf",
            content_type="application/pdf",
            storage_path="/tmp/doc-123.pdf",
            status=DocumentStatus.FAILED,
            file_size=1024,
            error_message="OCR processing failed",
            created_at=datetime(2025, 1, 1, 10, 0, 0, tzinfo=timezone.utc),
            updated_at=datetime(2025, 1, 1, 10, 5, 0, tzinfo=timezone.utc),
        )
        
        mock_db.get_document.return_value = doc
        
        response = client.get("/api/v1/documents/doc-123")
        
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "failed"
        assert data["error_message"] == "OCR processing failed"
    
    def test_get_document_detail_not_found(self, mock_db: MagicMock) -> None:
        """Test 404 for non-existent document."""
        mock_db.get_document.return_value = None
        
        response = client.get("/api/v1/documents/non-existent-id")
        
        assert response.status_code == 404
        assert "Document not found" in response.json()["detail"]


class TestGetDocumentExtractionEndpoint:
    """Tests for GET /api/v1/documents/{document_id}/extraction endpoint."""
    
    def test_get_extraction_success(self, mock_db: MagicMock) -> None:
        """Test successful extraction retrieval with fields."""
        # Arrange
        doc = Document(
            id="doc-123",
            filename="contract.pdf",
            content_type="application/pdf",
            storage_path="/tmp/doc-123.pdf",
            status=DocumentStatus.COMPLETED,
        )
        
        extraction = Extraction(
            id="ext-456",
            document_id="doc-123",
            status=ExtractionStatus.COMPLETED,
            overall_confidence=0.95,
            confidence_scores={"parties": 0.98, "financial": 0.92},
            extracted_at=datetime(2025, 1, 1, 10, 30, 0, tzinfo=timezone.utc),
        )
        
        fields = [
            ExtractionField(
                id="field-1",
                extraction_id="ext-456",
                field_name="buyer_name",
                field_value="John Smith",
                confidence=0.98,
                source_page=1,
                source_bbox=BoundingBox(x=100.0, y=200.0, width=150.0, height=20.0),
                verified=False,
            ),
            ExtractionField(
                id="field-2",
                extraction_id="ext-456",
                field_name="purchase_price",
                field_value="$500,000",
                confidence=0.95,
                source_page=2,
                source_bbox=BoundingBox(x=300.0, y=400.0, width=100.0, height=20.0),
                verified=True,
                verified_by="admin@example.com",
                verified_at=datetime(2025, 1, 2, 10, 0, 0, tzinfo=timezone.utc),
            ),
        ]
        
        mock_db.get_document.return_value = doc
        mock_db.get_extraction_by_document.return_value = extraction
        mock_db.list_extraction_fields.return_value = fields
        
        # Act
        response = client.get("/api/v1/documents/doc-123/extraction")
        
        # Assert
        assert response.status_code == 200
        data = response.json()
        assert data["document_id"] == "doc-123"
        assert data["extraction_id"] == "ext-456"
        assert data["status"] == "completed"
        assert data["overall_confidence"] == 0.95
        assert data["confidence_scores"] == {"parties": 0.98, "financial": 0.92}
        
        # Check fields
        assert len(data["fields"]) == 2
        
        # First field
        assert data["fields"][0]["field_name"] == "buyer_name"
        assert data["fields"][0]["field_value"] == "John Smith"
        assert data["fields"][0]["confidence"] == 0.98
        assert data["fields"][0]["source_page"] == 1
        assert data["fields"][0]["source_bbox"] == {"x": 100.0, "y": 200.0, "width": 150.0, "height": 20.0}
        assert data["fields"][0]["verified"] is False
        
        # Second field (verified)
        assert data["fields"][1]["field_name"] == "purchase_price"
        assert data["fields"][1]["field_value"] == "$500,000"
        assert data["fields"][1]["verified"] is True
        assert data["fields"][1]["verified_by"] == "admin@example.com"
    
    def test_get_extraction_no_extraction(self, mock_db: MagicMock) -> None:
        """Test extraction endpoint when no extraction exists yet."""
        doc = Document(
            id="doc-123",
            filename="contract.pdf",
            content_type="application/pdf",
            storage_path="/tmp/doc-123.pdf",
            status=DocumentStatus.PENDING,
        )
        
        mock_db.get_document.return_value = doc
        mock_db.get_extraction_by_document.return_value = None
        
        response = client.get("/api/v1/documents/doc-123/extraction")
        
        assert response.status_code == 200
        data = response.json()
        assert data["document_id"] == "doc-123"
        assert data["extraction_id"] is None
        assert data["status"] == "pending"
        assert data["overall_confidence"] == 0.0
        assert data["fields"] == []
    
    def test_get_extraction_document_not_found(self, mock_db: MagicMock) -> None:
        """Test 404 when document doesn't exist."""
        mock_db.get_document.return_value = None
        
        response = client.get("/api/v1/documents/non-existent/extraction")
        
        assert response.status_code == 404
        assert "Document not found" in response.json()["detail"]
    
    def test_get_extraction_field_without_bbox(self, mock_db: MagicMock) -> None:
        """Test extraction field without bounding box."""
        doc = Document(
            id="doc-123",
            filename="contract.pdf",
            content_type="application/pdf",
            storage_path="/tmp/doc-123.pdf",
            status=DocumentStatus.COMPLETED,
        )
        
        extraction = Extraction(
            id="ext-456",
            document_id="doc-123",
            status=ExtractionStatus.COMPLETED,
            overall_confidence=0.90,
        )
        
        fields = [
            ExtractionField(
                id="field-1",
                extraction_id="ext-456",
                field_name="notes",
                field_value="Some text without source",
                confidence=0.75,
                source_page=None,
                source_bbox=None,
            ),
        ]
        
        mock_db.get_document.return_value = doc
        mock_db.get_extraction_by_document.return_value = extraction
        mock_db.list_extraction_fields.return_value = fields
        
        response = client.get("/api/v1/documents/doc-123/extraction")
        
        assert response.status_code == 200
        data = response.json()
        assert len(data["fields"]) == 1
        assert data["fields"][0]["field_name"] == "notes"
        assert data["fields"][0]["source_page"] is None
        assert data["fields"][0]["source_bbox"] is None


class TestDocumentListResponseStructure:
    """Tests for response structure validation."""
    
    def test_list_response_includes_all_metadata(self, mock_db: MagicMock) -> None:
        """Verify list response includes all expected metadata fields."""
        doc = Document(
            id="doc-1",
            filename="contract.pdf",
            content_type="application/pdf",
            storage_path="/tmp/doc-1.pdf",
            status=DocumentStatus.COMPLETED,
            file_size=1024,
            page_count=5,
            created_at=datetime(2025, 1, 1, 10, 0, 0, tzinfo=timezone.utc),
            updated_at=datetime(2025, 1, 1, 10, 5, 0, tzinfo=timezone.utc),
        )
        
        mock_db.count_documents.return_value = 1
        mock_db.list_documents.return_value = [doc]
        
        response = client.get("/api/v1/documents")
        
        assert response.status_code == 200
        data = response.json()
        
        # Check response structure
        assert "items" in data
        assert "total" in data
        assert "page" in data
        assert "page_size" in data
        
        # Check item structure
        item = data["items"][0]
        assert "document_id" in item
        assert "filename" in item
        assert "status" in item
        assert "file_size" in item
        assert "page_count" in item
        assert "created_at" in item
        assert "updated_at" in item
    
    def test_detail_response_includes_all_fields(self, mock_db: MagicMock) -> None:
        """Verify detail response includes all expected fields."""
        doc = Document(
            id="doc-123",
            filename="contract.pdf",
            content_type="application/pdf",
            storage_path="/tmp/doc-123.pdf",
            status=DocumentStatus.COMPLETED,
            file_size=1024,
            page_count=5,
            error_message=None,
            created_at=datetime(2025, 1, 1, 10, 0, 0, tzinfo=timezone.utc),
            updated_at=datetime(2025, 1, 1, 10, 5, 0, tzinfo=timezone.utc),
        )
        
        mock_db.get_document.return_value = doc
        
        response = client.get("/api/v1/documents/doc-123")
        
        assert response.status_code == 200
        data = response.json()
        
        # Check all expected fields are present
        expected_fields = [
            "document_id", "filename", "content_type", "status",
            "file_size", "page_count", "error_message", "created_at", "updated_at"
        ]
        for field in expected_fields:
            assert field in data, f"Missing field: {field}"
    
    def test_extraction_response_includes_all_fields(self, mock_db: MagicMock) -> None:
        """Verify extraction response includes all expected fields."""
        doc = Document(
            id="doc-123",
            filename="contract.pdf",
            content_type="application/pdf",
            storage_path="/tmp/doc-123.pdf",
            status=DocumentStatus.COMPLETED,
        )
        
        extraction = Extraction(
            id="ext-456",
            document_id="doc-123",
            status=ExtractionStatus.COMPLETED,
            overall_confidence=0.95,
            confidence_scores={"parties": 0.98},
            extracted_at=datetime(2025, 1, 1, 10, 30, 0, tzinfo=timezone.utc),
        )
        
        field = ExtractionField(
            id="field-1",
            extraction_id="ext-456",
            field_name="buyer_name",
            field_value="John Smith",
            confidence=0.98,
            source_page=1,
            source_bbox=BoundingBox(x=100.0, y=200.0, width=150.0, height=20.0),
            verified=True,
            verified_by="admin@example.com",
            verified_at=datetime(2025, 1, 2, 10, 0, 0, tzinfo=timezone.utc),
        )
        
        mock_db.get_document.return_value = doc
        mock_db.get_extraction_by_document.return_value = extraction
        mock_db.list_extraction_fields.return_value = [field]
        
        response = client.get("/api/v1/documents/doc-123/extraction")
        
        assert response.status_code == 200
        data = response.json()
        
        # Check extraction-level fields
        extraction_fields = [
            "document_id", "extraction_id", "status", "overall_confidence",
            "confidence_scores", "extracted_at", "fields"
        ]
        for field in extraction_fields:
            assert field in data, f"Missing extraction field: {field}"
        
        # Check field-level structure
        field_data = data["fields"][0]
        field_expected = [
            "field_name", "field_value", "confidence", "source_page",
            "source_bbox", "verified", "verified_by", "verified_at"
        ]
        for field_name in field_expected:
            assert field_name in field_data, f"Missing field attribute: {field_name}"
