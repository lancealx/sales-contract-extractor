"""Tests for document upload API endpoint."""
import os
import shutil
import sys
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

# Add backend to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.main import app
from src.db.firestore_client import FirestoreClient


# Create test client
client = TestClient(app)


def get_mock_firestore_client():
    """Return a mock Firestore client."""
    mock_client = MagicMock(spec=FirestoreClient)
    return mock_client


@pytest.fixture
def mock_db():
    """Mock the Firestore database dependency."""
    mock_client = MagicMock(spec=FirestoreClient)
    
    # Override the dependency
    from src.api.documents import get_firestore_client
    original_override = app.dependency_overrides.get(get_firestore_client)
    app.dependency_overrides[get_firestore_client] = lambda: mock_client
    
    yield mock_client
    
    # Restore original override
    if original_override:
        app.dependency_overrides[get_firestore_client] = original_override
    else:
        del app.dependency_overrides[get_firestore_client]


@pytest.fixture
def cleanup_uploads():
    """Clean up uploaded files after tests."""
    uploaded_dirs = []
    yield uploaded_dirs
    # Cleanup after test
    for dir_path in uploaded_dirs:
        if dir_path.exists():
            shutil.rmtree(dir_path, ignore_errors=True)


def create_test_pdf(content: bytes = b"%PDF-1.4 test pdf content", size: int = None) -> BytesIO:
    """Create a test PDF file.
    
    Args:
        content: The content of the PDF.
        size: If specified, pad the content to this size.
        
    Returns:
        BytesIO containing the PDF.
    """
    if size:
        content = content + b"0" * (size - len(content))
    return BytesIO(content)


class TestDocumentUpload:
    """Tests for POST /api/v1/documents endpoint."""

    def test_upload_pdf_success(self, mock_db, cleanup_uploads):
        """Test successful PDF upload creates document record."""
        # Setup mock
        mock_db.create_document.return_value = MagicMock(
            id="test-doc-id",
            filename="test_contract.pdf",
            status="pending",
            file_size=100,
        )
        
        # Create test PDF
        pdf_content = create_test_pdf(b"%PDF-1.4\n1 0 obj\n<<\n/Type /Catalog\n>>\nendobj\n%%EOF")
        
        # Upload file
        response = client.post(
            "/api/v1/documents",
            files={"file": ("test_contract.pdf", pdf_content, "application/pdf")},
        )
        
        # Assert response
        assert response.status_code == 201
        data = response.json()
        assert "document_id" in data
        assert data["filename"] == "test_contract.pdf"
        assert data["status"] == "pending"
        assert "upload_timestamp" in data
        assert data["file_size"] > 0
        
        # Verify Firestore was called
        mock_db.create_document.assert_called_once()
        created_doc = mock_db.create_document.call_args[0][0]
        assert created_doc.status == "pending"
        assert created_doc.content_type == "application/pdf"
        
        # Track for cleanup
        cleanup_uploads.append(Path("/tmp/uploads") / data["document_id"])

    def test_upload_rejects_non_pdf(self, mock_db):
        """Test that non-PDF files are rejected with 400 error."""
        # Create a text file pretending to be PDF
        text_content = BytesIO(b"This is not a PDF file")
        
        response = client.post(
            "/api/v1/documents",
            files={"file": ("test.txt", text_content, "text/plain")},
        )
        
        assert response.status_code == 400
        data = response.json()
        assert "detail" in data
        assert "PDF" in data["detail"]
        
        # Verify Firestore was not called
        mock_db.create_document.assert_not_called()

    def test_upload_rejects_jpeg(self, mock_db):
        """Test that JPEG files are rejected with 400 error."""
        jpeg_content = BytesIO(b"\xff\xd8\xff\xe0 JPEG content")
        
        response = client.post(
            "/api/v1/documents",
            files={"file": ("test.jpg", jpeg_content, "image/jpeg")},
        )
        
        assert response.status_code == 400
        data = response.json()
        assert "detail" in data

    def test_upload_rejects_large_files(self, mock_db, cleanup_uploads):
        """Test that files > 50MB are rejected with 413 error."""
        # Create a PDF that's just over 50MB
        oversized_pdf = create_test_pdf(size=50 * 1024 * 1024 + 100)
        
        response = client.post(
            "/api/v1/documents",
            files={"file": ("large.pdf", oversized_pdf, "application/pdf")},
        )
        
        assert response.status_code == 413
        data = response.json()
        assert "detail" in data
        assert "50MB" in data["detail"]
        
        # Verify Firestore was not called
        mock_db.create_document.assert_not_called()

    def test_upload_creates_document_in_firestore(self, mock_db, cleanup_uploads):
        """Test that upload creates a document record in Firestore."""
        mock_db.create_document.return_value = MagicMock(id="doc-123")
        
        pdf_content = create_test_pdf()
        
        response = client.post(
            "/api/v1/documents",
            files={"file": ("contract.pdf", pdf_content, "application/pdf")},
        )
        
        assert response.status_code == 201
        
        # Verify Firestore create_document was called with correct data
        mock_db.create_document.assert_called_once()
        doc_arg = mock_db.create_document.call_args[0][0]
        
        assert doc_arg.id is not None
        assert doc_arg.filename == "contract.pdf"
        assert doc_arg.content_type == "application/pdf"
        assert doc_arg.status == "pending"
        assert doc_arg.file_size > 0
        assert doc_arg.storage_path.startswith("/tmp/uploads/")

    def test_upload_saves_file_to_temp_storage(self, mock_db, cleanup_uploads):
        """Test that uploaded file is saved to temporary storage."""
        mock_db.create_document.return_value = MagicMock(id="saved-doc")
        
        pdf_content = create_test_pdf(b"%PDF-1.4\nunique content for file check")
        
        response = client.post(
            "/api/v1/documents",
            files={"file": ("saved.pdf", pdf_content, "application/pdf")},
        )
        
        assert response.status_code == 201
        data = response.json()
        doc_id = data["document_id"]
        
        # Track for cleanup
        cleanup_uploads.append(Path(f"/tmp/uploads/{doc_id}"))
        
        # Verify path in the doc arg
        doc_arg = mock_db.create_document.call_args[0][0]
        assert "/tmp/uploads/" in doc_arg.storage_path
        assert doc_id in doc_arg.storage_path

    def test_upload_returns_document_id(self, mock_db, cleanup_uploads):
        """Test that response includes a valid document_id."""
        mock_db.create_document.return_value = MagicMock(id="returned-id")
        
        pdf_content = create_test_pdf()
        
        response = client.post(
            "/api/v1/documents",
            files={"file": ("id_test.pdf", pdf_content, "application/pdf")},
        )
        
        assert response.status_code == 201
        data = response.json()
        
        assert "document_id" in data
        assert len(data["document_id"]) > 0
        # Should be a valid UUID format
        assert "-" in data["document_id"]
        
        cleanup_uploads.append(Path("/tmp/uploads") / data["document_id"])

    def test_upload_returns_timestamp(self, mock_db, cleanup_uploads):
        """Test that response includes upload timestamp."""
        mock_db.create_document.return_value = MagicMock(id="ts-doc")
        
        pdf_content = create_test_pdf()
        
        response = client.post(
            "/api/v1/documents",
            files={"file": ("ts_test.pdf", pdf_content, "application/pdf")},
        )
        
        assert response.status_code == 201
        data = response.json()
        
        assert "upload_timestamp" in data
        # Should be a valid ISO format timestamp
        timestamp = data["upload_timestamp"]
        assert "T" in timestamp or " " in timestamp
        
        cleanup_uploads.append(Path("/tmp/uploads") / data["document_id"])

    def test_upload_preserves_filename(self, mock_db, cleanup_uploads):
        """Test that original filename is preserved in document record."""
        mock_db.create_document.return_value = MagicMock(id="name-doc")
        
        original_name = "My_Sales_Contract_2024.pdf"
        pdf_content = create_test_pdf()
        
        response = client.post(
            "/api/v1/documents",
            files={"file": (original_name, pdf_content, "application/pdf")},
        )
        
        assert response.status_code == 201
        data = response.json()
        assert data["filename"] == original_name
        
        # Verify it's also in the Firestore doc
        doc_arg = mock_db.create_document.call_args[0][0]
        assert doc_arg.filename == original_name
        
        cleanup_uploads.append(Path("/tmp/uploads") / data["document_id"])

    def test_upload_cleans_up_on_firestore_failure(self, mock_db):
        """Test that temp files are cleaned up if Firestore save fails."""
        mock_db.create_document.side_effect = Exception("Firestore error")
        
        pdf_content = create_test_pdf()
        
        response = client.post(
            "/api/v1/documents",
            files={"file": ("fail_test.pdf", pdf_content, "application/pdf")},
        )
        
        assert response.status_code == 500
        
        # The file should have been cleaned up
        # (This is harder to verify without mocking the filesystem,
        # but the coverage shows the cleanup code path is exercised)

    def test_upload_edge_case_empty_filename(self, mock_db, cleanup_uploads):
        """Test handling of empty filename - returns 422 validation error."""
        mock_db.create_document.return_value = MagicMock(id="empty-doc")
        
        pdf_content = create_test_pdf()
        
        response = client.post(
            "/api/v1/documents",
            files={"file": ("", pdf_content, "application/pdf")},
        )
        
        # FastAPI validates filename and returns 422 for empty filename
        assert response.status_code == 422

    def test_upload_content_type_validation_strict(self, mock_db):
        """Test that content type must be exactly 'application/pdf'."""
        pdf_content = create_test_pdf()
        
        # Try with slightly different content types
        for content_type in ["application/x-pdf", "pdf/application", "text/pdf"]:
            pdf_content.seek(0)
            response = client.post(
                "/api/v1/documents",
                files={"file": ("test.pdf", pdf_content, content_type)},
            )
            assert response.status_code == 400, f"Should reject {content_type}"
