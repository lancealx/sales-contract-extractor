"""Tests for Firestore client."""
import pytest
import os
from unittest.mock import Mock, patch, MagicMock
from datetime import datetime
from google.cloud import firestore

from src.db.firestore_client import FirestoreClient, FirestoreConfig, get_firestore_client
from src.models.document import Document, Extraction, ExtractionField, DocumentStatus, ExtractionStatus


class TestFirestoreConfig:
    """Tests for FirestoreConfig."""
    
    def test_default_config(self):
        """Test default configuration."""
        with patch.dict(os.environ, {}, clear=True):
            config = FirestoreConfig()
            assert config.project_id == ""
            assert config.credentials_path is None
            assert config.emulator_host is None
            assert not config.is_emulator_mode()
    
    def test_config_from_env(self):
        """Test configuration from environment variables."""
        env_vars = {
            "FIREBASE_PROJECT_ID": "test-project",
            "GOOGLE_APPLICATION_CREDENTIALS": "/path/to/creds.json",
            "FIRESTORE_EMULATOR_HOST": "localhost:8080",
        }
        with patch.dict(os.environ, env_vars, clear=True):
            config = FirestoreConfig()
            assert config.project_id == "test-project"
            assert config.credentials_path == "/path/to/creds.json"
            assert config.emulator_host == "localhost:8080"
            assert config.is_emulator_mode()
    
    def test_config_explicit_values(self):
        """Test configuration with explicit values."""
        config = FirestoreConfig(
            project_id="explicit-project",
            credentials_path="/explicit/path.json",
        )
        assert config.project_id == "explicit-project"
        assert config.credentials_path == "/explicit/path.json"


class TestFirestoreClientConnection:
    """Tests for Firestore client connection."""
    
    @patch("src.db.firestore_client.firestore.Client")
    def test_connect_with_default_credentials(self, mock_client_class):
        """Test connecting with default credentials."""
        mock_client = Mock()
        mock_client.project = "test-project"
        mock_client_class.return_value = mock_client
        
        config = FirestoreConfig(project_id="test-project")
        client = FirestoreClient(config)
        client.connect()
        
        mock_client_class.assert_called_once_with(project="test-project")
        assert client._client is not None
    
    @patch("src.db.firestore_client.firestore.Client")
    def test_connect_with_emulator(self, mock_client_class):
        """Test connecting to emulator."""
        mock_client = Mock()
        mock_client_class.return_value = mock_client
        
        config = FirestoreConfig(
            project_id="demo-project",
            emulator_host="localhost:8080",
        )
        client = FirestoreClient(config)
        client.connect()
        
        mock_client_class.assert_called_once()
        call_args = mock_client_class.call_args
        assert call_args.kwargs["project"] == "demo-project"
    
    def test_connect_already_connected(self):
        """Test connecting when already connected."""
        client = FirestoreClient()
        client._client = Mock()
        
        result = client.connect()
        assert result is client
    
    def test_client_property_initializes_connection(self):
        """Test that client property initializes connection."""
        with patch.object(FirestoreClient, "connect") as mock_connect:
            client = FirestoreClient()
            mock_client = Mock()
            client._client = mock_client
            
            result = client.client
            assert result is mock_client
    
    def test_close_connection(self):
        """Test closing connection."""
        client = FirestoreClient()
        mock_firestore_client = Mock()
        client._client = mock_firestore_client
        
        client.close()
        mock_firestore_client.close.assert_called_once()
        assert client._client is None
    
    def test_context_manager(self):
        """Test using client as context manager."""
        with patch.object(FirestoreClient, "connect") as mock_connect:
            with patch.object(FirestoreClient, "close") as mock_close:
                with FirestoreClient() as client:
                    assert isinstance(client, FirestoreClient)
                mock_close.assert_called_once()


class TestFirestoreClientDocuments:
    """Tests for document CRUD operations."""
    
    @pytest.fixture
    def mock_client(self):
        """Create a mock Firestore client."""
        with patch("src.db.firestore_client.firestore.Client") as mock_client_class:
            mock_client = Mock()
            mock_client.project = "test-project"
            mock_client_class.return_value = mock_client
            yield mock_client
    
    @pytest.fixture
    def firestore_client(self, mock_client):
        """Create a FirestoreClient with mocked underlying client."""
        config = FirestoreConfig(project_id="test-project")
        client = FirestoreClient(config)
        client._client = mock_client
        return client
    
    def test_create_document(self, firestore_client, mock_client):
        """Test creating a document."""
        mock_doc_ref = Mock()
        mock_doc_ref.id = "doc123"
        mock_collection = Mock()
        mock_collection.document.return_value = mock_doc_ref
        mock_client.collection.return_value = mock_collection
        
        doc = Document(
            filename="test.pdf",
            content_type="application/pdf",
            storage_path="uploads/test.pdf",
        )
        
        result = firestore_client.create_document(doc)
        
        assert result.id == "doc123"
        mock_doc_ref.set.assert_called_once()
        call_args = mock_doc_ref.set.call_args[0][0]
        assert call_args["filename"] == "test.pdf"
        assert call_args["content_type"] == "application/pdf"
    
    def test_get_document_exists(self, firestore_client, mock_client):
        """Test getting an existing document."""
        mock_doc_ref = Mock()
        mock_snapshot = Mock()
        mock_snapshot.exists = True
        mock_snapshot.id = "doc123"
        mock_snapshot.to_dict.return_value = {
            "filename": "test.pdf",
            "content_type": "application/pdf",
            "storage_path": "uploads/test.pdf",
            "status": "uploaded",
            "created_at": datetime.utcnow(),
            "updated_at": datetime.utcnow(),
        }
        mock_doc_ref.get.return_value = mock_snapshot
        mock_client.collection.return_value.document.return_value = mock_doc_ref
        
        result = firestore_client.get_document("doc123")
        
        assert result is not None
        assert result.id == "doc123"
        assert result.filename == "test.pdf"
    
    def test_get_document_not_exists(self, firestore_client, mock_client):
        """Test getting a non-existent document."""
        mock_doc_ref = Mock()
        mock_snapshot = Mock()
        mock_snapshot.exists = False
        mock_doc_ref.get.return_value = mock_snapshot
        mock_client.collection.return_value.document.return_value = mock_doc_ref
        
        result = firestore_client.get_document("nonexistent")
        
        assert result is None
    
    def test_update_document(self, firestore_client, mock_client):
        """Test updating a document."""
        mock_doc_ref = Mock()
        mock_client.collection.return_value.document.return_value = mock_doc_ref
        
        doc = Document(
            id="doc123",
            filename="updated.pdf",
            content_type="application/pdf",
            storage_path="uploads/updated.pdf",
        )
        
        result = firestore_client.update_document(doc)
        
        assert result.id == "doc123"
        mock_doc_ref.update.assert_called_once()
    
    def test_update_document_without_id_raises(self, firestore_client):
        """Test updating a document without ID raises error."""
        doc = Document(
            filename="test.pdf",
            content_type="application/pdf",
            storage_path="uploads/test.pdf",
        )
        
        with pytest.raises(ValueError, match="must have an ID"):
            firestore_client.update_document(doc)
    
    def test_update_document_status(self, firestore_client, mock_client):
        """Test updating document status."""
        mock_doc_ref = Mock()
        mock_client.collection.return_value.document.return_value = mock_doc_ref
        
        firestore_client.update_document_status("doc123", "processing")
        
        mock_doc_ref.update.assert_called_once()
        call_args = mock_doc_ref.update.call_args[0][0]
        assert call_args["status"] == "processing"
        assert "updated_at" in call_args
    
    def test_delete_document(self, firestore_client, mock_client):
        """Test deleting a document."""
        mock_doc_ref = Mock()
        
        # Mock the collection().document() chain for documents
        mock_doc_collection = Mock()
        mock_doc_collection.document.return_value = mock_doc_ref
        
        # Mock the query chain for extractions
        # get_extraction_by_document uses: where().order_by().limit().stream()
        mock_limit = Mock()
        mock_limit.stream.return_value = []
        mock_order_by = Mock()
        mock_order_by.limit.return_value = mock_limit
        mock_order_by.stream.return_value = []
        mock_extraction_collection = Mock()
        mock_extraction_collection.where.return_value.order_by.return_value = mock_order_by
        
        def mock_collection(name):
            if name == "documents":
                return mock_doc_collection
            elif name == "extractions":
                return mock_extraction_collection
            elif name == "extraction_fields":
                mock_field_query = Mock()
                mock_field_query.stream.return_value = []
                mock_field_collection = Mock()
                mock_field_collection.where.return_value.order_by.return_value = mock_field_query
                return mock_field_collection
            return Mock()
        
        mock_client.collection.side_effect = mock_collection
        
        result = firestore_client.delete_document("doc123")
        
        assert result is True
        mock_doc_ref.delete.assert_called_once()


class TestFirestoreClientExtractions:
    """Tests for extraction CRUD operations."""
    
    @pytest.fixture
    def mock_client(self):
        """Create a mock Firestore client."""
        with patch("src.db.firestore_client.firestore.Client") as mock_client_class:
            mock_client = Mock()
            mock_client.project = "test-project"
            mock_client_class.return_value = mock_client
            yield mock_client
    
    @pytest.fixture
    def firestore_client(self, mock_client):
        """Create a FirestoreClient with mocked underlying client."""
        config = FirestoreConfig(project_id="test-project")
        client = FirestoreClient(config)
        client._client = mock_client
        return client
    
    def test_create_extraction(self, firestore_client, mock_client):
        """Test creating an extraction."""
        mock_doc_ref = Mock()
        mock_doc_ref.id = "ext123"
        mock_collection = Mock()
        mock_collection.document.return_value = mock_doc_ref
        mock_client.collection.return_value = mock_collection
        
        extraction = Extraction(
            document_id="doc123",
            status=ExtractionStatus.PENDING,
        )
        
        result = firestore_client.create_extraction(extraction)
        
        assert result.id == "ext123"
        mock_doc_ref.set.assert_called_once()
    
    def test_get_extraction_by_document(self, firestore_client, mock_client):
        """Test getting extraction by document ID."""
        mock_snapshot = Mock()
        mock_snapshot.id = "ext123"
        mock_snapshot.to_dict.return_value = {
            "document_id": "doc123",
            "status": "completed",
            "confidence_scores": {},
            "overall_confidence": 0.9,
            "created_at": datetime.utcnow(),
            "updated_at": datetime.utcnow(),
        }
        mock_query = Mock()
        mock_query.stream.return_value = [mock_snapshot]
        mock_client.collection.return_value.where.return_value.order_by.return_value.limit.return_value = mock_query
        
        result = firestore_client.get_extraction_by_document("doc123")
        
        assert result is not None
        assert result.id == "ext123"
        assert result.document_id == "doc123"
    
    def test_list_extractions_by_document(self, firestore_client, mock_client):
        """Test listing extractions by document."""
        mock_snapshot = Mock()
        mock_snapshot.id = "ext123"
        mock_snapshot.to_dict.return_value = {
            "document_id": "doc123",
            "status": "completed",
            "confidence_scores": {},
            "overall_confidence": 0.0,
            "created_at": datetime.utcnow(),
            "updated_at": datetime.utcnow(),
        }
        mock_query = Mock()
        mock_query.stream.return_value = [mock_snapshot]
        mock_client.collection.return_value.where.return_value.order_by.return_value = mock_query
        
        results = firestore_client.list_extractions_by_document("doc123")
        
        assert len(results) == 1
        assert results[0].id == "ext123"


class TestFirestoreClientExtractionFields:
    """Tests for extraction field CRUD operations."""
    
    @pytest.fixture
    def mock_client(self):
        """Create a mock Firestore client."""
        with patch("src.db.firestore_client.firestore.Client") as mock_client_class:
            mock_client = Mock()
            mock_client.project = "test-project"
            mock_client_class.return_value = mock_client
            yield mock_client
    
    @pytest.fixture
    def firestore_client(self, mock_client):
        """Create a FirestoreClient with mocked underlying client."""
        config = FirestoreConfig(project_id="test-project")
        client = FirestoreClient(config)
        client._client = mock_client
        return client
    
    def test_create_extraction_field(self, firestore_client, mock_client):
        """Test creating an extraction field."""
        mock_doc_ref = Mock()
        mock_doc_ref.id = "field123"
        mock_collection = Mock()
        mock_collection.document.return_value = mock_doc_ref
        mock_client.collection.return_value = mock_collection
        
        field = ExtractionField(
            extraction_id="ext123",
            field_name="buyer_name",
            field_value="John Doe",
            confidence=0.95,
        )
        
        result = firestore_client.create_extraction_field(field)
        
        assert result.id == "field123"
        mock_doc_ref.set.assert_called_once()
    
    def test_create_extraction_fields_batch(self, firestore_client, mock_client):
        """Test creating multiple extraction fields in batch."""
        mock_batch = Mock()
        mock_client.batch.return_value = mock_batch
        
        mock_doc_ref = Mock()
        mock_doc_ref.id = "field123"
        mock_client.collection.return_value.document.return_value = mock_doc_ref
        
        fields = [
            ExtractionField(
                extraction_id="ext123",
                field_name="buyer_name",
                field_value="John Doe",
                confidence=0.95,
            ),
            ExtractionField(
                extraction_id="ext123",
                field_name="sale_price",
                field_value="$500,000",
                confidence=0.88,
            ),
        ]
        
        results = firestore_client.create_extraction_fields_batch(fields)
        
        assert len(results) == 2
        mock_batch.commit.assert_called_once()
    
    def test_verify_extraction_field(self, firestore_client, mock_client):
        """Test verifying an extraction field."""
        mock_doc_ref = Mock()
        mock_snapshot = Mock()
        mock_snapshot.id = "field123"
        mock_snapshot.to_dict.return_value = {
            "extraction_id": "ext123",
            "field_name": "buyer_name",
            "field_value": "Jane Doe",
            "confidence": 0.95,
            "verified": True,
            "verified_by": "admin@example.com",
            "verified_at": datetime.utcnow(),
            "created_at": datetime.utcnow(),
        }
        mock_doc_ref.get.return_value = mock_snapshot
        mock_client.collection.return_value.document.return_value = mock_doc_ref
        
        result = firestore_client.verify_extraction_field(
            "field123", "Jane Doe", "admin@example.com"
        )
        
        assert result is not None
        assert result.verified is True
        assert result.verified_by == "admin@example.com"
        mock_doc_ref.update.assert_called_once()
    
    def test_get_extraction_field_by_name(self, firestore_client, mock_client):
        """Test getting extraction field by name."""
        mock_snapshot = Mock()
        mock_snapshot.id = "field123"
        mock_snapshot.to_dict.return_value = {
            "extraction_id": "ext123",
            "field_name": "buyer_name",
            "field_value": "John Doe",
            "confidence": 0.95,
            "created_at": datetime.utcnow(),
        }
        mock_query = Mock()
        mock_query.stream.return_value = [mock_snapshot]
        mock_client.collection.return_value.where.return_value.where.return_value.limit.return_value = mock_query
        
        result = firestore_client.get_extraction_field_by_name("ext123", "buyer_name")
        
        assert result is not None
        assert result.field_name == "buyer_name"
        assert result.field_value == "John Doe"


class TestGetFirestoreClient:
    """Tests for get_firestore_client factory function."""
    
    @patch("src.db.firestore_client.firestore.Client")
    def test_get_firestore_client_caches_instance(self, mock_client_class):
        """Test that get_firestore_client caches the client instance."""
        mock_client = Mock()
        mock_client.project = "test-project"
        mock_client_class.return_value = mock_client
        
        # Clear cache before test
        get_firestore_client.cache_clear()
        
        client1 = get_firestore_client()
        client2 = get_firestore_client()
        
        assert client1 is client2
        mock_client_class.assert_called_once()
