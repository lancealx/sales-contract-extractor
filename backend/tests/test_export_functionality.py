"""Tests for extraction export functionality."""
import json
from datetime import datetime, timezone
from io import BytesIO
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


@pytest.fixture
def mock_document():
    """Create a mock document for testing."""
    return Document(
        id="doc-123",
        filename="test_contract.pdf",
        content_type="application/pdf",
        storage_path="/tmp/uploads/doc-123/doc-123.pdf",
        status=DocumentStatus.COMPLETED,
        file_size=1024,
        page_count=5,
        created_at=datetime(2024, 1, 15, 10, 30, 0, tzinfo=timezone.utc),
        updated_at=datetime(2024, 1, 15, 10, 35, 0, tzinfo=timezone.utc),
    )


@pytest.fixture
def mock_extraction():
    """Create a mock extraction for testing."""
    return Extraction(
        id="ext-456",
        document_id="doc-123",
        status=ExtractionStatus.COMPLETED,
        overall_confidence=0.85,
        confidence_scores={
            "parties": 0.90,
            "property": 0.88,
            "financial": 0.82,
        },
        extracted_at=datetime(2024, 1, 15, 10, 35, 0, tzinfo=timezone.utc),
        created_at=datetime(2024, 1, 15, 10, 35, 0, tzinfo=timezone.utc),
        updated_at=datetime(2024, 1, 15, 10, 35, 0, tzinfo=timezone.utc),
    )


@pytest.fixture
def mock_extraction_fields():
    """Create mock extraction fields for testing."""
    return [
        ExtractionField(
            id="field-1",
            extraction_id="ext-456",
            field_name="buyer_name",
            field_value="John Doe",
            original_value="John Doe",
            confidence=0.95,
            source_page=1,
            source_bbox=BoundingBox(x=100, y=200, width=150, height=20),
            verified=True,
            verified_by="user@example.com",
            verified_at=datetime(2024, 1, 15, 11, 0, 0, tzinfo=timezone.utc),
            created_at=datetime(2024, 1, 15, 10, 35, 0, tzinfo=timezone.utc),
            updated_at=datetime(2024, 1, 15, 11, 0, 0, tzinfo=timezone.utc),
        ),
        ExtractionField(
            id="field-2",
            extraction_id="ext-456",
            field_name="seller_name",
            field_value="Jane Smith",
            original_value="Jane Smith",
            confidence=0.92,
            source_page=1,
            source_bbox=BoundingBox(x=100, y=250, width=150, height=20),
            verified=False,
            created_at=datetime(2024, 1, 15, 10, 35, 0, tzinfo=timezone.utc),
            updated_at=datetime(2024, 1, 15, 10, 35, 0, tzinfo=timezone.utc),
        ),
        ExtractionField(
            id="field-3",
            extraction_id="ext-456",
            field_name="purchase_price",
            field_value="$500,000",
            original_value="$50000",
            confidence=0.75,
            source_page=2,
            source_bbox=BoundingBox(x=200, y=300, width=100, height=20),
            verified=True,
            verified_by="admin@example.com",
            verified_at=datetime(2024, 1, 15, 11, 5, 0, tzinfo=timezone.utc),
            corrected_by="admin@example.com",
            corrected_at=datetime(2024, 1, 15, 11, 5, 0, tzinfo=timezone.utc),
            correction_notes="Fixed missing comma and zeros",
            created_at=datetime(2024, 1, 15, 10, 35, 0, tzinfo=timezone.utc),
            updated_at=datetime(2024, 1, 15, 11, 5, 0, tzinfo=timezone.utc),
        ),
    ]


class TestExportJson:
    """Tests for JSON export endpoint."""

    def test_export_json_success(self, mock_db: MagicMock, mock_document, mock_extraction, mock_extraction_fields):
        """Test successful JSON export."""
        mock_db.get_document.return_value = mock_document
        mock_db.get_extraction_by_document.return_value = mock_extraction
        mock_db.list_extraction_fields.return_value = mock_extraction_fields

        response = client.get("/api/v1/documents/doc-123/export/json")

        assert response.status_code == 200
        assert response.headers["content-type"] == "application/json"
        assert "content-disposition" in response.headers
        assert "extraction_doc-123" in response.headers["content-disposition"]
        assert ".json" in response.headers["content-disposition"]

        # Parse the JSON content
        data = json.loads(response.content)
        assert "export_metadata" in data
        assert "document" in data
        assert "extraction" in data
        assert "fields" in data
        assert "audit_trail" in data

        # Verify export metadata
        assert data["export_metadata"]["document_id"] == "doc-123"
        assert data["export_metadata"]["filename"] == "test_contract.pdf"
        assert data["export_metadata"]["export_format"] == "json"

        # Verify document data
        assert data["document"]["document_id"] == "doc-123"
        assert data["document"]["filename"] == "test_contract.pdf"
        assert data["document"]["file_size"] == 1024

        # Verify extraction data
        assert data["extraction"]["extraction_id"] == "ext-456"
        assert data["extraction"]["overall_confidence"] == 0.85

        # Verify fields
        assert len(data["fields"]) == 3
        field_names = [f["field_name"] for f in data["fields"]]
        assert "buyer_name" in field_names
        assert "seller_name" in field_names
        assert "purchase_price" in field_names

        # Verify audit trail
        assert data["audit_trail"]["total_fields"] == 3
        assert data["audit_trail"]["verified_fields"] == 2
        assert data["audit_trail"]["corrected_fields"] == 1

    def test_export_json_document_not_found(self, mock_db: MagicMock):
        """Test JSON export when document doesn't exist."""
        mock_db.get_document.return_value = None

        response = client.get("/api/v1/documents/nonexistent/export/json")

        assert response.status_code == 404
        assert "Document not found" in response.json()["detail"]

    def test_export_json_no_extraction(self, mock_db: MagicMock, mock_document):
        """Test JSON export when extraction doesn't exist."""
        mock_db.get_document.return_value = mock_document
        mock_db.get_extraction_by_document.return_value = None

        response = client.get("/api/v1/documents/doc-123/export/json")

        assert response.status_code == 404
        assert "No extraction found" in response.json()["detail"]

    def test_export_json_includes_source_mappings(self, mock_db: MagicMock, mock_document, mock_extraction, mock_extraction_fields):
        """Test JSON export includes source mappings."""
        mock_db.get_document.return_value = mock_document
        mock_db.get_extraction_by_document.return_value = mock_extraction
        mock_db.list_extraction_fields.return_value = mock_extraction_fields

        response = client.get("/api/v1/documents/doc-123/export/json")
        data = json.loads(response.content)

        # Find buyer_name field
        buyer_field = next(f for f in data["fields"] if f["field_name"] == "buyer_name")
        assert buyer_field["source_page"] == 1
        assert buyer_field["source_bbox"] == {"x": 100, "y": 200, "width": 150, "height": 20}

    def test_export_json_includes_corrections(self, mock_db: MagicMock, mock_document, mock_extraction, mock_extraction_fields):
        """Test JSON export includes correction history."""
        mock_db.get_document.return_value = mock_document
        mock_db.get_extraction_by_document.return_value = mock_extraction
        mock_db.list_extraction_fields.return_value = mock_extraction_fields

        response = client.get("/api/v1/documents/doc-123/export/json")
        data = json.loads(response.content)

        # Find purchase_price field with correction
        price_field = next(f for f in data["fields"] if f["field_name"] == "purchase_price")
        assert price_field["original_value"] == "$50000"
        assert price_field["corrected_by"] == "admin@example.com"
        assert price_field["correction_notes"] == "Fixed missing comma and zeros"

        # Verify audit trail includes correction details
        assert len(data["audit_trail"]["corrections"]) == 1
        correction = data["audit_trail"]["corrections"][0]
        assert correction["field_name"] == "purchase_price"
        assert correction["original_value"] == "$50000"
        assert correction["corrected_value"] == "$500,000"


class TestExportCsv:
    """Tests for CSV export endpoint."""

    def test_export_csv_success(self, mock_db: MagicMock, mock_document, mock_extraction, mock_extraction_fields):
        """Test successful CSV export."""
        mock_db.get_document.return_value = mock_document
        mock_db.get_extraction_by_document.return_value = mock_extraction
        mock_db.list_extraction_fields.return_value = mock_extraction_fields

        response = client.get("/api/v1/documents/doc-123/export/csv")

        assert response.status_code == 200
        assert response.headers["content-type"] == "text/csv; charset=utf-8"
        assert "content-disposition" in response.headers
        assert "extraction_doc-123" in response.headers["content-disposition"]
        assert ".csv" in response.headers["content-disposition"]

        # Parse CSV content
        content = response.content.decode("utf-8")
        lines = content.strip().split("\n")

        # Check metadata comments
        assert lines[0].startswith("# Document Export")
        assert "doc-123" in content
        assert "test_contract.pdf" in content

        # Check header row
        header_row = [l for l in lines if l.startswith("field_name")][0]
        assert "field_name" in header_row
        assert "field_value" in header_row
        assert "confidence" in header_row
        assert "verified" in header_row

        # Check data rows exist
        assert "buyer_name" in content
        assert "John Doe" in content
        assert "seller_name" in content
        assert "Jane Smith" in content

    def test_export_csv_document_not_found(self, mock_db: MagicMock):
        """Test CSV export when document doesn't exist."""
        mock_db.get_document.return_value = None

        response = client.get("/api/v1/documents/nonexistent/export/csv")

        assert response.status_code == 404
        assert "Document not found" in response.json()["detail"]

    def test_export_csv_no_extraction(self, mock_db: MagicMock, mock_document):
        """Test CSV export when extraction doesn't exist."""
        mock_db.get_document.return_value = mock_document
        mock_db.get_extraction_by_document.return_value = None

        response = client.get("/api/v1/documents/doc-123/export/csv")

        assert response.status_code == 404
        assert "No extraction found" in response.json()["detail"]

    def test_export_csv_sorted_fields(self, mock_db: MagicMock, mock_document, mock_extraction, mock_extraction_fields):
        """Test CSV export has fields sorted alphabetically."""
        mock_db.get_document.return_value = mock_document
        mock_db.get_extraction_by_document.return_value = mock_extraction
        mock_db.list_extraction_fields.return_value = mock_extraction_fields

        response = client.get("/api/v1/documents/doc-123/export/csv")
        content = response.content.decode("utf-8")
        lines = content.strip().split("\n")

        # Find data rows (non-comment, non-empty)
        data_lines = [l for l in lines if not l.startswith("#") and l.strip()]
        # First data line after header should be alphabetically first field
        # Header is field_name,field_value,...
        # Data rows follow
        data_rows = [l for l in data_lines if not l.startswith("field_name")]
        
        # Fields should be sorted: buyer_name, purchase_price, seller_name
        field_names = [row.split(",")[0] for row in data_rows]
        assert field_names == sorted(field_names)

    def test_export_csv_includes_audit_trail(self, mock_db: MagicMock, mock_document, mock_extraction, mock_extraction_fields):
        """Test CSV export includes audit trail in comments."""
        mock_db.get_document.return_value = mock_document
        mock_db.get_extraction_by_document.return_value = mock_extraction
        mock_db.list_extraction_fields.return_value = mock_extraction_fields

        response = client.get("/api/v1/documents/doc-123/export/csv")
        content = response.content.decode("utf-8")

        # Check audit trail in comments
        assert "# Total Fields:" in content
        assert "# Verified Fields:" in content
        assert "# Corrected Fields:" in content
        assert "3" in content  # Total fields count
        assert "2" in content  # Verified fields count (or 1 for corrected)


class TestExportCommon:
    """Common tests for both export formats."""

    def test_export_filename_format_json(self, mock_db: MagicMock, mock_document, mock_extraction, mock_extraction_fields):
        """Test JSON export filename includes document ID and timestamp."""
        mock_db.get_document.return_value = mock_document
        mock_db.get_extraction_by_document.return_value = mock_extraction
        mock_db.list_extraction_fields.return_value = mock_extraction_fields

        response = client.get("/api/v1/documents/doc-123/export/json")
        
        content_disposition = response.headers["content-disposition"]
        filename = content_disposition.split("filename=")[1].strip('"')
        
        # Filename format: extraction_{document_id}_{timestamp}.json
        assert filename.startswith("extraction_doc-123_")
        assert filename.endswith(".json")
        # Should contain timestamp (8 digits for date + underscore + 6 digits for time)
        timestamp_part = filename.replace("extraction_doc-123_", "").replace(".json", "")
        assert len(timestamp_part) == 15  # YYYYMMDD_HHMMSS
        assert "_" in timestamp_part

    def test_export_filename_format_csv(self, mock_db: MagicMock, mock_document, mock_extraction, mock_extraction_fields):
        """Test CSV export filename includes document ID and timestamp."""
        mock_db.get_document.return_value = mock_document
        mock_db.get_extraction_by_document.return_value = mock_extraction
        mock_db.list_extraction_fields.return_value = mock_extraction_fields

        response = client.get("/api/v1/documents/doc-123/export/csv")
        
        content_disposition = response.headers["content-disposition"]
        filename = content_disposition.split("filename=")[1].strip('"')
        
        # Filename format: extraction_{document_id}_{timestamp}.csv
        assert filename.startswith("extraction_doc-123_")
        assert filename.endswith(".csv")
        # Should contain timestamp
        timestamp_part = filename.replace("extraction_doc-123_", "").replace(".csv", "")
        assert len(timestamp_part) == 15  # YYYYMMDD_HHMMSS
        assert "_" in timestamp_part

    def test_export_empty_fields(self, mock_db: MagicMock, mock_document, mock_extraction):
        """Test export with no extraction fields."""
        mock_db.get_document.return_value = mock_document
        mock_db.get_extraction_by_document.return_value = mock_extraction
        mock_db.list_extraction_fields.return_value = []

        # JSON export should handle empty fields
        response_json = client.get("/api/v1/documents/doc-123/export/json")
        data = json.loads(response_json.content)
        assert data["fields"] == []
        assert data["audit_trail"]["total_fields"] == 0

        # CSV export should handle empty fields
        response_csv = client.get("/api/v1/documents/doc-123/export/csv")
        content = response_csv.content.decode("utf-8")
        assert "# Total Fields:,0" in content
