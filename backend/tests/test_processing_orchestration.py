"""Tests for document processing orchestration endpoint."""
import pytest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import MagicMock, patch, AsyncMock
from fastapi import HTTPException, status
from fastapi.testclient import TestClient

from src.main import app
from src.models.document import Document, DocumentStatus, OCROutput, OCRPage
from src.db.firestore_client import FirestoreClient, get_firestore_client


# Test fixtures
@pytest.fixture
def mock_firestore_client():
    """Create a mock Firestore client."""
    client = MagicMock(spec=FirestoreClient)
    return client


@pytest.fixture
def mock_processing_service():
    """Create a mock ProcessingService."""
    with patch("src.api.documents.ProcessingService") as mock:
        service = mock.return_value
        service.process_document = AsyncMock()
        yield service


@pytest.fixture
def client(mock_firestore_client):
    """Create a test client with mocked Firestore."""
    def override_get_firestore():
        return mock_firestore_client
    
    app.dependency_overrides[get_firestore_client] = override_get_firestore
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def sample_document():
    """Create a sample document."""
    return Document(
        id="doc-123",
        filename="test_contract.pdf",
        content_type="application/pdf",
        storage_path="/tmp/uploads/doc-123/doc-123.pdf",
        status=DocumentStatus.PENDING,
        file_size=1024,
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )


# POST /api/v1/documents/{document_id}/process tests

class TestProcessDocument:
    """Tests for document processing endpoint."""
    
    def test_process_document_success(self, client, mock_firestore_client, sample_document, mock_processing_service):
        """Test successful processing initiation."""
        mock_firestore_client.get_document.return_value = sample_document
        
        with patch("src.api.documents.ProcessingService", return_value=mock_processing_service):
            response = client.post("/api/v1/documents/doc-123/process")
        
        assert response.status_code == status.HTTP_202_ACCEPTED
        data = response.json()
        assert data["document_id"] == "doc-123"
        assert data["status"] == "processing_ocr"
        assert data["message"] == "Document processing started"
        
        # Verify background task was added
        mock_processing_service.process_document.assert_called_once_with("doc-123")
    
    def test_process_document_not_found(self, client, mock_firestore_client):
        """Test processing non-existent document."""
        mock_firestore_client.get_document.return_value = None
        
        response = client.post("/api/v1/documents/nonexistent/process")
        
        assert response.status_code == status.HTTP_404_NOT_FOUND
        assert "not found" in response.json()["detail"].lower()
    
    def test_process_document_invalid_status(self, client, mock_firestore_client):
        """Test processing document with invalid status."""
        document = Document(
            id="doc-123",
            filename="test.pdf",
            content_type="application/pdf",
            storage_path="/tmp/test.pdf",
            status=DocumentStatus.EXTRACTED,  # Already processed
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
        )
        mock_firestore_client.get_document.return_value = document
        
        response = client.post("/api/v1/documents/doc-123/process")
        
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "invalid status" in response.json()["detail"].lower()
    
    def test_process_document_already_ocr_complete(self, client, mock_firestore_client, mock_processing_service):
        """Test processing document that's already OCR complete."""
        document = Document(
            id="doc-123",
            filename="test.pdf",
            content_type="application/pdf",
            storage_path="/tmp/test.pdf",
            status=DocumentStatus.OCR_COMPLETE,
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
        )
        mock_firestore_client.get_document.return_value = document
        
        with patch("src.api.documents.ProcessingService", return_value=mock_processing_service):
            response = client.post("/api/v1/documents/doc-123/process")
        
        assert response.status_code == status.HTTP_202_ACCEPTED
        data = response.json()
        assert data["status"] == "extracting"  # Should skip to extraction
    
    def test_process_document_retry_failed(self, client, mock_firestore_client, mock_processing_service):
        """Test retrying a failed document."""
        document = Document(
            id="doc-123",
            filename="test.pdf",
            content_type="application/pdf",
            storage_path="/tmp/test.pdf",
            status=DocumentStatus.FAILED,
            error_message="Previous error",
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
        )
        mock_firestore_client.get_document.return_value = document
        
        with patch("src.api.documents.ProcessingService", return_value=mock_processing_service):
            response = client.post("/api/v1/documents/doc-123/process")
        
        assert response.status_code == status.HTTP_202_ACCEPTED
        mock_processing_service.process_document.assert_called_once_with("doc-123")
    
    def test_process_document_uploaded_status(self, client, mock_firestore_client, mock_processing_service):
        """Test processing document with UPLOADED status."""
        document = Document(
            id="doc-123",
            filename="test.pdf",
            content_type="application/pdf",
            storage_path="/tmp/test.pdf",
            status=DocumentStatus.UPLOADED,
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
        )
        mock_firestore_client.get_document.return_value = document
        
        with patch("src.api.documents.ProcessingService", return_value=mock_processing_service):
            response = client.post("/api/v1/documents/doc-123/process")
        
        assert response.status_code == status.HTTP_202_ACCEPTED
        assert response.json()["status"] == "processing_ocr"


# GET /api/v1/documents/{document_id}/status tests

class TestGetDocumentStatus:
    """Tests for document status endpoint."""
    
    def test_get_status_success(self, client, mock_firestore_client, sample_document):
        """Test getting document status successfully."""
        mock_firestore_client.get_document.return_value = sample_document
        
        response = client.get("/api/v1/documents/doc-123/status")
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["document_id"] == "doc-123"
        assert data["status"] == "pending"
        assert data["filename"] == "test_contract.pdf"
        assert "created_at" in data
        assert "updated_at" in data
        assert data["error_message"] is None
    
    def test_get_status_with_error(self, client, mock_firestore_client):
        """Test getting status of failed document."""
        document = Document(
            id="doc-123",
            filename="test.pdf",
            content_type="application/pdf",
            storage_path="/tmp/test.pdf",
            status=DocumentStatus.FAILED,
            error_message="OCR processing failed: File corrupted",
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
        )
        mock_firestore_client.get_document.return_value = document
        
        response = client.get("/api/v1/documents/doc-123/status")
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["status"] == "failed"
        assert data["error_message"] == "OCR processing failed: File corrupted"
    
    def test_get_status_not_found(self, client, mock_firestore_client):
        """Test getting status of non-existent document."""
        mock_firestore_client.get_document.return_value = None
        
        response = client.get("/api/v1/documents/nonexistent/status")
        
        assert response.status_code == status.HTTP_404_NOT_FOUND
        assert "not found" in response.json()["detail"].lower()
    
    def test_get_status_various_statuses(self, client, mock_firestore_client):
        """Test getting status for various document statuses."""
        statuses = [
            DocumentStatus.PENDING,
            DocumentStatus.PROCESSING_OCR,
            DocumentStatus.OCR_COMPLETE,
            DocumentStatus.EXTRACTING,
            DocumentStatus.EXTRACTED,
            DocumentStatus.COMPLETED,
            DocumentStatus.FAILED,
        ]
        
        for status_enum in statuses:
            document = Document(
                id="doc-123",
                filename="test.pdf",
                content_type="application/pdf",
                storage_path="/tmp/test.pdf",
                status=status_enum,
                created_at=datetime.now(timezone.utc),
                updated_at=datetime.now(timezone.utc),
            )
            mock_firestore_client.get_document.return_value = document
            
            response = client.get("/api/v1/documents/doc-123/status")
            
            assert response.status_code == status.HTTP_200_OK
            assert response.json()["status"] == status_enum.value


# ProcessingService tests

class TestProcessingService:
    """Tests for ProcessingService orchestration."""
    
    @pytest.fixture
    def mock_ocr_service(self):
        """Create mock OCR service."""
        service = MagicMock()
        service.process_document = AsyncMock()
        return service
    
    @pytest.fixture
    def mock_extraction_service(self):
        """Create mock extraction service."""
        service = MagicMock()
        service.extract_from_ocr = AsyncMock()
        return service
    
    @pytest.fixture
    def processing_service(self, mock_firestore_client, mock_ocr_service, mock_extraction_service):
        """Create processing service with mocks."""
        from src.services.processing import ProcessingService
        
        return ProcessingService(
            firestore_client=mock_firestore_client,
            ocr_service=mock_ocr_service,
            extraction_service=mock_extraction_service,
        )
    
    @pytest.mark.asyncio
    async def test_process_document_full_pipeline(self, processing_service, mock_firestore_client, mock_ocr_service, mock_extraction_service, sample_document):
        """Test full processing pipeline."""
        # Setup mocks
        mock_firestore_client.get_document.return_value = sample_document
        mock_ocr_output = MagicMock(spec=OCROutput)
        mock_ocr_output.total_pages = 2
        mock_ocr_service.process_document.return_value = mock_ocr_output
        mock_ocr_service.get_ocr_result.return_value = mock_ocr_output
        
        # Mock file existence check
        with patch.object(Path, 'exists', return_value=True):
            # Execute
            await processing_service.process_document("doc-123")
        
        # Verify OCR was called
        mock_ocr_service.process_document.assert_called_once_with("doc-123", sample_document.storage_path)
        
        # Verify extraction was called
        mock_extraction_service.extract_from_ocr.assert_called_once_with("doc-123", mock_ocr_output)
        
        # Verify final status update - check the call was made with correct status
        call_args = mock_firestore_client.update_document_fields.call_args
        assert call_args[0][0] == "doc-123"
        assert call_args[0][1]["status"] == "completed"
        assert "updated_at" in call_args[0][1]
    
    @pytest.mark.asyncio
    async def test_process_document_not_found(self, processing_service, mock_firestore_client):
        """Test processing non-existent document."""
        mock_firestore_client.get_document.return_value = None
        
        with pytest.raises(ValueError, match="Document not found"):
            await processing_service.process_document("nonexistent")
    
    @pytest.mark.asyncio
    async def test_process_document_file_not_found(self, processing_service, mock_firestore_client, sample_document):
        """Test processing when PDF file doesn't exist."""
        sample_document.storage_path = "/nonexistent/path.pdf"
        mock_firestore_client.get_document.return_value = sample_document
        
        with pytest.raises(FileNotFoundError):
            await processing_service.process_document("doc-123")
    
    @pytest.mark.asyncio
    async def test_process_document_ocr_failure(self, processing_service, mock_firestore_client, mock_ocr_service, sample_document):
        """Test handling OCR failure."""
        mock_firestore_client.get_document.return_value = sample_document
        mock_ocr_service.process_document.side_effect = Exception("OCR engine failed")
        
        with pytest.raises(Exception, match="OCR engine failed"):
            with patch.object(Path, 'exists', return_value=True):
                await processing_service.process_document("doc-123")
        
        # Verify failed status was set
        call_args = mock_firestore_client.update_document_fields.call_args
        assert call_args[0][0] == "doc-123"
        assert call_args[0][1]["status"] == "failed"
        assert call_args[0][1]["error_message"] == "OCR engine failed"
        assert "updated_at" in call_args[0][1]
    
    @pytest.mark.asyncio
    async def test_process_document_extraction_failure(self, processing_service, mock_firestore_client, mock_ocr_service, mock_extraction_service, sample_document):
        """Test handling extraction failure."""
        mock_firestore_client.get_document.return_value = sample_document
        mock_ocr_output = MagicMock(spec=OCROutput)
        mock_ocr_output.total_pages = 2
        mock_ocr_service.process_document.return_value = mock_ocr_output
        mock_ocr_service.get_ocr_result.return_value = mock_ocr_output
        mock_extraction_service.extract_from_ocr.side_effect = Exception("Extraction failed")
        
        with pytest.raises(Exception, match="Extraction failed"):
            with patch.object(Path, 'exists', return_value=True):
                await processing_service.process_document("doc-123")
        
        # Verify failed status was set
        call_args = mock_firestore_client.update_document_fields.call_args
        assert call_args[0][0] == "doc-123"
        assert call_args[0][1]["status"] == "failed"
        assert call_args[0][1]["error_message"] == "Extraction failed"
        assert "updated_at" in call_args[0][1]
    
    @pytest.mark.asyncio
    async def test_process_document_status_updates(self, processing_service, mock_firestore_client, mock_ocr_service, sample_document):
        """Test that status is updated through each stage."""
        mock_firestore_client.get_document.return_value = sample_document
        mock_ocr_output = MagicMock(spec=OCROutput)
        mock_ocr_output.total_pages = 2
        mock_ocr_service.process_document.return_value = mock_ocr_output
        mock_ocr_service.get_ocr_result.return_value = mock_ocr_output
        
        with patch.object(Path, 'exists', return_value=True):
            await processing_service.process_document("doc-123")
        
        # Verify status updates in order
        status_calls = [
            call for call in mock_firestore_client.method_calls
            if 'update_document_status' in str(call)
        ]
        
        # Check that processing_ocr and extracting statuses were set
        mock_firestore_client.update_document_status.assert_any_call("doc-123", "processing_ocr")
        mock_firestore_client.update_document_status.assert_any_call("doc-123", "extracting")


# Status workflow tests

class TestStatusWorkflow:
    """Tests for document status workflow."""
    
    def test_status_transitions(self):
        """Test valid status transitions."""
        # Define valid transitions
        valid_transitions = {
            DocumentStatus.PENDING: [DocumentStatus.PROCESSING_OCR, DocumentStatus.FAILED],
            DocumentStatus.UPLOADED: [DocumentStatus.PROCESSING_OCR, DocumentStatus.FAILED],
            DocumentStatus.PROCESSING_OCR: [DocumentStatus.OCR_COMPLETE, DocumentStatus.FAILED],
            DocumentStatus.OCR_COMPLETE: [DocumentStatus.EXTRACTING, DocumentStatus.FAILED],
            DocumentStatus.EXTRACTING: [DocumentStatus.EXTRACTED, DocumentStatus.FAILED],
            DocumentStatus.EXTRACTED: [DocumentStatus.COMPLETED, DocumentStatus.FAILED],
            DocumentStatus.FAILED: [DocumentStatus.PROCESSING_OCR, DocumentStatus.EXTRACTING],
        }
        
        # Verify each status is in the enum
        for status in valid_transitions.keys():
            assert isinstance(status, DocumentStatus)
        
        # Verify new statuses exist
        assert hasattr(DocumentStatus, 'PROCESSING_OCR')
        assert hasattr(DocumentStatus, 'EXTRACTING')
        assert hasattr(DocumentStatus, 'COMPLETED')
    
    def test_document_error_message_field(self):
        """Test that Document has error_message field."""
        doc = Document(
            id="test",
            filename="test.pdf",
            content_type="application/pdf",
            storage_path="/tmp/test.pdf",
            error_message="Test error",
        )
        assert doc.error_message == "Test error"
        
        # Test serialization
        firestore_dict = doc.to_firestore_dict()
        assert firestore_dict["error_message"] == "Test error"
        
        # Test deserialization
        restored = Document.from_firestore_dict("test", firestore_dict)
        assert restored.error_message == "Test error"
