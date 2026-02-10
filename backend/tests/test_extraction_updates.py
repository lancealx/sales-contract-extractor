"""Tests for extraction update and correction API endpoints."""
import pytest
from datetime import datetime, timezone
from unittest.mock import Mock, patch, MagicMock

# Mock langextract before importing main
with patch.dict("sys.modules", {"langextract": Mock()}):
    from fastapi.testclient import TestClient
    from src.main import app
    from src.models.document import (
        ExtractionField,
        Extraction,
        BoundingBox,
        ExtractionStatus,
    )
    from src.db.firestore_client import FirestoreClient
    from src.api.extractions import get_firestore_client as get_extractions_firestore_client


# Fixtures

@pytest.fixture
def client(mock_db):
    """Create test client with mocked database."""
    return TestClient(app)


# Test fixtures

@pytest.fixture
def mock_firestore_client():
    """Create a mock FirestoreClient."""
    return Mock(spec=FirestoreClient)


@pytest.fixture
def mock_db(mock_firestore_client):
    """Mock the Firestore database dependency for extractions API."""
    # Override the dependency
    original_override = app.dependency_overrides.get(get_extractions_firestore_client)
    app.dependency_overrides[get_extractions_firestore_client] = lambda: mock_firestore_client
    
    yield mock_firestore_client
    
    # Restore original override
    if original_override:
        app.dependency_overrides[get_extractions_firestore_client] = original_override
    else:
        del app.dependency_overrides[get_extractions_firestore_client]


@pytest.fixture
def sample_extraction():
    """Create a sample extraction."""
    return Extraction(
        id="ext_123",
        document_id="doc_123",
        status=ExtractionStatus.COMPLETED,
        overall_confidence=0.85,
        confidence_scores={"parties": 0.9, "property": 0.8},
        extracted_at=datetime.now(timezone.utc),
    )


@pytest.fixture
def sample_extraction_field():
    """Create a sample extraction field."""
    return ExtractionField(
        id="field_123",
        extraction_id="ext_123",
        field_name="purchase_price",
        field_value="$500,000",
        confidence=0.95,
        source_page=1,
        source_bbox=BoundingBox(x=100, y=200, width=150, height=30),
        verified=False,
    )


@pytest.fixture
def verified_extraction_field():
    """Create a verified extraction field."""
    return ExtractionField(
        id="field_123",
        extraction_id="ext_123",
        field_name="purchase_price",
        field_value="$550,000",
        original_value="$500,000",
        confidence=0.95,
        source_page=1,
        source_bbox=BoundingBox(x=100, y=200, width=150, height=30),
        verified=True,
        verified_by="user_123",
        verified_at=datetime.now(timezone.utc),
        corrected_by="user_123",
        corrected_at=datetime.now(timezone.utc),
        correction_notes="Updated based on contract amendments",
    )


# Tests for single field update endpoint

class TestSingleFieldUpdate:
    """Tests for PATCH /api/v1/extractions/{extraction_id}/fields/{field_name}"""
    
    def test_update_field_success(self, client, mock_db, sample_extraction, sample_extraction_field):
        """Test successful field update with correction tracking."""
        # Setup mocks
        mock_db.get_extraction.return_value = sample_extraction
        mock_db.get_extraction_field_by_name.return_value = sample_extraction_field
        
        # Create expected updated field
        updated_field = ExtractionField(
            id="field_123",
            extraction_id="ext_123",
            field_name="purchase_price",
            field_value="$550,000",
            original_value="$500,000",
            confidence=0.95,
            source_page=1,
            source_bbox=BoundingBox(x=100, y=200, width=150, height=30),
            verified=True,
            verified_by="user_123",
            verified_at=datetime.now(timezone.utc),
            corrected_by="user_123",
            corrected_at=datetime.now(timezone.utc),
            correction_notes="Price was negotiated up",
        )
        mock_db.update_extraction_field_correction.return_value = updated_field
        
        # Make request
        response = client.patch(
            "/api/v1/extractions/ext_123/fields/purchase_price",
            json={
                "value": "$550,000",
                "corrected_by": "user_123",
                "notes": "Price was negotiated up",
                "is_verified": True,
            },
        )
        
        # Verify response
        assert response.status_code == 200
        data = response.json()
        assert data["field_id"] == "field_123"
        assert data["field_name"] == "purchase_price"
        assert data["field_value"] == "$550,000"
        assert data["original_value"] == "$500,000"
        assert data["verified"] is True
        assert data["corrected_by"] == "user_123"
        assert data["correction_notes"] == "Price was negotiated up"
        
        # Verify mock calls
        mock_db.get_extraction.assert_called_once_with("ext_123")
        mock_db.get_extraction_field_by_name.assert_called_once_with("ext_123", "purchase_price")
        mock_db.update_extraction_field_correction.assert_called_once_with(
            field_id="field_123",
            new_value="$550,000",
            corrected_by="user_123",
            notes="Price was negotiated up",
            is_verified=True,
        )
    
    def test_update_field_without_verification(self, client, mock_db, sample_extraction, sample_extraction_field):
        """Test field update without marking as verified."""
        mock_db.get_extraction.return_value = sample_extraction
        mock_db.get_extraction_field_by_name.return_value = sample_extraction_field
        
        updated_field = ExtractionField(
            id="field_123",
            extraction_id="ext_123",
            field_name="buyer_name",
            field_value="John Smith",
            original_value=None,
            confidence=0.85,
            verified=False,
            corrected_by="user_123",
            corrected_at=datetime.now(timezone.utc),
        )
        mock_db.update_extraction_field_correction.return_value = updated_field
        
        response = client.patch(
            "/api/v1/extractions/ext_123/fields/buyer_name",
            json={
                "value": "John Smith",
                "corrected_by": "user_123",
                "is_verified": False,
            },
        )
        
        assert response.status_code == 200
        data = response.json()
        assert data["field_value"] == "John Smith"
        assert data["verified"] is False
        assert data["corrected_by"] == "user_123"
        
        mock_db.update_extraction_field_correction.assert_called_once_with(
            field_id="field_123",
            new_value="John Smith",
            corrected_by="user_123",
            notes=None,
            is_verified=False,
        )
    
    def test_update_field_extraction_not_found(self, client, mock_db):
        """Test update when extraction doesn't exist."""
        mock_db.get_extraction.return_value = None
        
        response = client.patch(
            "/api/v1/extractions/nonexistent/fields/purchase_price",
            json={
                "value": "$550,000",
                "corrected_by": "user_123",
            },
        )
        
        assert response.status_code == 404
        assert "Extraction not found" in response.json()["detail"]
    
    def test_update_field_field_not_found(self, client, mock_db, sample_extraction):
        """Test update when field doesn't exist."""
        mock_db.get_extraction.return_value = sample_extraction
        mock_db.get_extraction_field_by_name.return_value = None
        
        response = client.patch(
            "/api/v1/extractions/ext_123/fields/nonexistent_field",
            json={
                "value": "$550,000",
                "corrected_by": "user_123",
            },
        )
        
        assert response.status_code == 404
        assert "Field not found" in response.json()["detail"]
    
    def test_update_field_empty_required_value(self, client, mock_db, sample_extraction, sample_extraction_field):
        """Test validation prevents empty values for required fields."""
        mock_db.get_extraction.return_value = sample_extraction
        mock_db.get_extraction_field_by_name.return_value = sample_extraction_field
        
        response = client.patch(
            "/api/v1/extractions/ext_123/fields/purchase_price",
            json={
                "value": "",
                "corrected_by": "user_123",
            },
        )
        
        assert response.status_code == 400
        assert "cannot be empty" in response.json()["detail"]
    
    def test_update_field_empty_optional_value_allowed(self, client, mock_db, sample_extraction):
        """Test that empty values are allowed for optional fields."""
        mock_db.get_extraction.return_value = sample_extraction
        
        optional_field = ExtractionField(
            id="field_456",
            extraction_id="ext_123",
            field_name="lender_name",
            field_value="Bank of America",
            confidence=0.75,
        )
        mock_db.get_extraction_field_by_name.return_value = optional_field
        
        updated_field = ExtractionField(
            id="field_456",
            extraction_id="ext_123",
            field_name="lender_name",
            field_value="",
            original_value="Bank of America",
            confidence=0.75,
            corrected_by="user_123",
            corrected_at=datetime.now(timezone.utc),
        )
        mock_db.update_extraction_field_correction.return_value = updated_field
        
        response = client.patch(
            "/api/v1/extractions/ext_123/fields/lender_name",
            json={
                "value": "",
                "corrected_by": "user_123",
                "notes": "Cash purchase, no lender",
            },
        )
        
        assert response.status_code == 200


# Tests for batch field update endpoint

class TestBatchFieldUpdate:
    """Tests for PATCH /api/v1/extractions/{extraction_id}/fields/batch"""
    
    def test_batch_update_success(self, client, mock_db, sample_extraction):
        """Test successful batch field update."""
        mock_db.get_extraction.return_value = sample_extraction
        
        # Setup mock fields
        field1 = ExtractionField(
            id="field_1",
            extraction_id="ext_123",
            field_name="purchase_price",
            field_value="$500,000",
            confidence=0.95,
        )
        field2 = ExtractionField(
            id="field_2",
            extraction_id="ext_123",
            field_name="buyer_name",
            field_value="",
            confidence=0.85,
        )
        
        mock_db.get_extraction_field_by_name.side_effect = [field1, field2]
        
        # Setup mock updated fields
        updated_field1 = ExtractionField(
            id="field_1",
            extraction_id="ext_123",
            field_name="purchase_price",
            field_value="$550,000",
            original_value="$500,000",
            confidence=0.95,
            verified=True,
            corrected_by="user_123",
            corrected_at=datetime.now(timezone.utc),
        )
        updated_field2 = ExtractionField(
            id="field_2",
            extraction_id="ext_123",
            field_name="buyer_name",
            field_value="Jane Doe",
            original_value=None,
            confidence=0.85,
            verified=True,
            corrected_by="user_123",
            corrected_at=datetime.now(timezone.utc),
        )
        
        mock_db.batch_update_extraction_fields.return_value = [updated_field1, updated_field2]
        
        # Make request
        response = client.patch(
            "/api/v1/extractions/ext_123/fields/batch",
            json={
                "corrected_by": "user_123",
                "fields": [
                    {"field_name": "purchase_price", "value": "$550,000"},
                    {"field_name": "buyer_name", "value": "Jane Doe"},
                ],
                "is_verified": True,
            },
        )
        
        # Verify response
        assert response.status_code == 200
        data = response.json()
        assert data["updated_count"] == 2
        assert len(data["fields"]) == 2
        
        # Verify fields in response
        field_names = [f["field_name"] for f in data["fields"]]
        assert "purchase_price" in field_names
        assert "buyer_name" in field_names
        
        # Verify first field has original_value tracked
        price_field = next(f for f in data["fields"] if f["field_name"] == "purchase_price")
        assert price_field["field_value"] == "$550,000"
        assert price_field["original_value"] == "$500,000"
        
        # Verify mock calls
        assert mock_db.get_extraction_field_by_name.call_count == 2
        mock_db.batch_update_extraction_fields.assert_called_once()
        
        # Verify batch call arguments
        batch_call_args = mock_db.batch_update_extraction_fields.call_args[0][0]
        assert len(batch_call_args) == 2
        assert batch_call_args[0]["field_id"] == "field_1"
        assert batch_call_args[0]["new_value"] == "$550,000"
        assert batch_call_args[0]["corrected_by"] == "user_123"
    
    def test_batch_update_with_notes(self, client, mock_db, sample_extraction):
        """Test batch update with individual field notes."""
        mock_db.get_extraction.return_value = sample_extraction
        
        field = ExtractionField(
            id="field_1",
            extraction_id="ext_123",
            field_name="closing_date",
            field_value="2024-03-01",
            confidence=0.90,
        )
        mock_db.get_extraction_field_by_name.return_value = field
        
        updated_field = ExtractionField(
            id="field_1",
            extraction_id="ext_123",
            field_name="closing_date",
            field_value="2024-04-15",
            original_value="2024-03-01",
            confidence=0.90,
            verified=True,
            corrected_by="user_123",
            corrected_at=datetime.now(timezone.utc),
            correction_notes="Extended for financing approval",
        )
        mock_db.batch_update_extraction_fields.return_value = [updated_field]
        
        response = client.patch(
            "/api/v1/extractions/ext_123/fields/batch",
            json={
                "corrected_by": "user_123",
                "fields": [
                    {
                        "field_name": "closing_date",
                        "value": "2024-04-15",
                        "notes": "Extended for financing approval",
                    },
                ],
            },
        )
        
        assert response.status_code == 200
        data = response.json()
        assert data["fields"][0]["correction_notes"] == "Extended for financing approval"
    
    def test_batch_update_empty_fields_list(self, client, mock_db):
        """Test batch update with empty fields list fails validation."""
        response = client.patch(
            "/api/v1/extractions/ext_123/fields/batch",
            json={
                "corrected_by": "user_123",
                "fields": [],
            },
        )
        
        assert response.status_code == 422  # Validation error
    
    def test_batch_update_extraction_not_found(self, client, mock_db):
        """Test batch update when extraction doesn't exist."""
        mock_db.get_extraction.return_value = None
        
        response = client.patch(
            "/api/v1/extractions/nonexistent/fields/batch",
            json={
                "corrected_by": "user_123",
                "fields": [
                    {"field_name": "purchase_price", "value": "$550,000"},
                ],
            },
        )
        
        assert response.status_code == 404
        assert "Extraction not found" in response.json()["detail"]
    
    def test_batch_update_field_not_found(self, client, mock_db, sample_extraction):
        """Test batch update when one field doesn't exist."""
        mock_db.get_extraction.return_value = sample_extraction
        mock_db.get_extraction_field_by_name.return_value = None
        
        response = client.patch(
            "/api/v1/extractions/ext_123/fields/batch",
            json={
                "corrected_by": "user_123",
                "fields": [
                    {"field_name": "nonexistent_field", "value": "value"},
                ],
            },
        )
        
        assert response.status_code == 404
        assert "Field not found" in response.json()["detail"]
    
    def test_batch_update_empty_required_value(self, client, mock_db, sample_extraction):
        """Test batch update validates required fields."""
        mock_db.get_extraction.return_value = sample_extraction
        
        field = ExtractionField(
            id="field_1",
            extraction_id="ext_123",
            field_name="purchase_price",
            field_value="$500,000",
            confidence=0.95,
        )
        mock_db.get_extraction_field_by_name.return_value = field
        
        response = client.patch(
            "/api/v1/extractions/ext_123/fields/batch",
            json={
                "corrected_by": "user_123",
                "fields": [
                    {"field_name": "purchase_price", "value": ""},
                ],
            },
        )
        
        assert response.status_code == 400
        assert "cannot be empty" in response.json()["detail"]


# Tests for Firestore client methods

class TestFirestoreFieldUpdate:
    """Tests for FirestoreClient field update methods."""
    
    @patch("src.db.firestore_client.firestore.Client")
    def test_update_extraction_field_correction(self, mock_firestore_class):
        """Test updating a field with correction tracking."""
        from src.db.firestore_client import FirestoreClient, FirestoreConfig
        
        # Setup mock
        mock_client = MagicMock()
        mock_firestore_class.return_value = mock_client
        mock_doc_ref = MagicMock()
        mock_client.collection.return_value.document.return_value = mock_doc_ref
        
        # Create mock snapshot for get_extraction_field
        mock_snapshot = MagicMock()
        mock_snapshot.exists = True
        mock_snapshot.id = "field_123"
        mock_snapshot.to_dict.return_value = {
            "extraction_id": "ext_123",
            "field_name": "purchase_price",
            "field_value": "$500,000",
            "confidence": 0.95,
            "verified": False,
            "created_at": datetime.utcnow(),
            "updated_at": datetime.utcnow(),
        }
        mock_doc_ref.get.return_value = mock_snapshot
        
        # Create client and test
        config = FirestoreConfig(emulator_host="localhost:8080")
        client = FirestoreClient(config)
        client.connect()
        
        # Call update method
        result = client.update_extraction_field_correction(
            field_id="field_123",
            new_value="$550,000",
            corrected_by="user_123",
            notes="Price adjustment",
            is_verified=True,
        )
        
        # Verify updates were made
        mock_doc_ref.update.assert_called_once()
        update_args = mock_doc_ref.update.call_args[0][0]
        
        assert update_args["field_value"] == "$550,000"
        assert update_args["corrected_by"] == "user_123"
        assert update_args["correction_notes"] == "Price adjustment"
        assert update_args["verified"] is True
        assert update_args["original_value"] == "$500,000"  # Original value tracked
        assert "corrected_at" in update_args
        assert "updated_at" in update_args
        
        # Verify returned field
        assert result.field_value == "$500,000"  # Returns from mock snapshot
        assert result.id == "field_123"
    
    @patch("src.db.firestore_client.firestore.Client")
    def test_update_extraction_field_no_value_change(self, mock_firestore_class):
        """Test updating field with same value doesn't create original_value."""
        from src.db.firestore_client import FirestoreClient, FirestoreConfig
        
        mock_client = MagicMock()
        mock_firestore_class.return_value = mock_client
        mock_doc_ref = MagicMock()
        mock_client.collection.return_value.document.return_value = mock_doc_ref
        
        mock_snapshot = MagicMock()
        mock_snapshot.exists = True
        mock_snapshot.id = "field_123"
        mock_snapshot.to_dict.return_value = {
            "extraction_id": "ext_123",
            "field_name": "buyer_name",
            "field_value": "John Smith",
            "confidence": 0.90,
            "verified": False,
            "created_at": datetime.utcnow(),
            "updated_at": datetime.utcnow(),
        }
        mock_doc_ref.get.return_value = mock_snapshot
        
        config = FirestoreConfig(emulator_host="localhost:8080")
        client = FirestoreClient(config)
        client.connect()
        
        # Update with same value
        client.update_extraction_field_correction(
            field_id="field_123",
            new_value="John Smith",  # Same as current value
            corrected_by="user_123",
            is_verified=True,
        )
        
        # Verify original_value is NOT set (since value didn't change)
        update_args = mock_doc_ref.update.call_args[0][0]
        assert "original_value" not in update_args
    
    @patch("src.db.firestore_client.firestore.Client")
    def test_update_extraction_field_not_found(self, mock_firestore_class):
        """Test updating non-existent field raises error."""
        from src.db.firestore_client import FirestoreClient, FirestoreConfig
        
        mock_client = MagicMock()
        mock_firestore_class.return_value = mock_client
        mock_doc_ref = MagicMock()
        mock_client.collection.return_value.document.return_value = mock_doc_ref
        
        # Field doesn't exist
        mock_snapshot = MagicMock()
        mock_snapshot.exists = False
        mock_doc_ref.get.return_value = mock_snapshot
        
        config = FirestoreConfig(emulator_host="localhost:8080")
        client = FirestoreClient(config)
        client.connect()
        
        with pytest.raises(ValueError, match="Field not found"):
            client.update_extraction_field_correction(
                field_id="nonexistent",
                new_value="value",
                corrected_by="user_123",
            )
    
    @patch("src.db.firestore_client.firestore.Client")
    def test_batch_update_extraction_fields(self, mock_firestore_class):
        """Test batch updating multiple fields."""
        from src.db.firestore_client import FirestoreClient, FirestoreConfig
        
        mock_client = MagicMock()
        mock_firestore_class.return_value = mock_client
        mock_doc_ref = MagicMock()
        mock_client.collection.return_value.document.return_value = mock_doc_ref
        
        # Mock snapshots for field lookups
        mock_snapshot1 = MagicMock()
        mock_snapshot1.exists = True
        mock_snapshot1.id = "field_1"
        mock_snapshot1.to_dict.return_value = {
            "extraction_id": "ext_123",
            "field_name": "purchase_price",
            "field_value": "$500,000",
            "confidence": 0.95,
            "verified": False,
            "created_at": datetime.utcnow(),
            "updated_at": datetime.utcnow(),
        }
        
        mock_snapshot2 = MagicMock()
        mock_snapshot2.exists = True
        mock_snapshot2.id = "field_2"
        mock_snapshot2.to_dict.return_value = {
            "extraction_id": "ext_123",
            "field_name": "buyer_name",
            "field_value": "",
            "confidence": 0.85,
            "verified": False,
            "created_at": datetime.utcnow(),
            "updated_at": datetime.utcnow(),
        }
        
        # Return different snapshots for each field lookup
        mock_doc_ref.get.side_effect = [mock_snapshot1, mock_snapshot1, mock_snapshot2, mock_snapshot2]
        
        config = FirestoreConfig(emulator_host="localhost:8080")
        client = FirestoreClient(config)
        client.connect()
        
        # Batch update
        updates = [
            {
                "field_id": "field_1",
                "new_value": "$550,000",
                "corrected_by": "user_123",
                "notes": "Price adjusted",
                "is_verified": True,
            },
            {
                "field_id": "field_2",
                "new_value": "Jane Doe",
                "corrected_by": "user_123",
                "is_verified": True,
            },
        ]
        
        results = client.batch_update_extraction_fields(updates)
        
        # Verify both fields were updated
        assert mock_doc_ref.update.call_count == 2
        
        # Verify returned results
        assert len(results) == 2


# Tests for audit trail tracking

class TestAuditTrail:
    """Tests for audit trail functionality in field updates."""
    
    def test_audit_trail_tracks_original_value(self, client, mock_db, sample_extraction):
        """Test that original extracted value is preserved for audit trail."""
        mock_db.get_extraction.return_value = sample_extraction
        
        original_field = ExtractionField(
            id="field_123",
            extraction_id="ext_123",
            field_name="purchase_price",
            field_value="$500,000",
            original_value=None,  # Not yet corrected
            confidence=0.95,
        )
        mock_db.get_extraction_field_by_name.return_value = original_field
        
        # After correction
        corrected_field = ExtractionField(
            id="field_123",
            extraction_id="ext_123",
            field_name="purchase_price",
            field_value="$550,000",
            original_value="$500,000",  # Original preserved
            confidence=0.95,
            verified=True,
            verified_by="user_123",
            corrected_by="user_123",
            corrected_at=datetime.now(timezone.utc),
            correction_notes="Final negotiated price",
        )
        mock_db.update_extraction_field_correction.return_value = corrected_field
        
        response = client.patch(
            "/api/v1/extractions/ext_123/fields/purchase_price",
            json={
                "value": "$550,000",
                "corrected_by": "user_123",
                "notes": "Final negotiated price",
            },
        )
        
        assert response.status_code == 200
        data = response.json()
        assert data["field_value"] == "$550,000"
        assert data["original_value"] == "$500,000"
        assert data["corrected_by"] == "user_123"
        assert data["correction_notes"] == "Final negotiated price"
    
    def test_audit_trail_preserves_multiple_corrections(self, client, mock_db, sample_extraction):
        """Test that original value is preserved even after multiple corrections."""
        mock_db.get_extraction.return_value = sample_extraction
        
        # Field already corrected once
        previously_corrected_field = ExtractionField(
            id="field_123",
            extraction_id="ext_123",
            field_name="closing_date",
            field_value="2024-03-01",
            original_value="2024-01-15",  # Already has original
            confidence=0.90,
            corrected_by="user_111",
            corrected_at=datetime.now(timezone.utc),
        )
        mock_db.get_extraction_field_by_name.return_value = previously_corrected_field
        
        # Second correction
        second_correction = ExtractionField(
            id="field_123",
            extraction_id="ext_123",
            field_name="closing_date",
            field_value="2024-04-15",
            original_value="2024-01-15",  # Original preserved
            confidence=0.90,
            verified=True,
            corrected_by="user_222",  # New corrector
            corrected_at=datetime.now(timezone.utc),
        )
        mock_db.update_extraction_field_correction.return_value = second_correction
        
        response = client.patch(
            "/api/v1/extractions/ext_123/fields/closing_date",
            json={
                "value": "2024-04-15",
                "corrected_by": "user_222",
            },
        )
        
        assert response.status_code == 200
        data = response.json()
        # Original value from first extraction is preserved
        assert data["original_value"] == "2024-01-15"
        assert data["corrected_by"] == "user_222"
    
    def test_timestamps_recorded(self, client, mock_db, sample_extraction):
        """Test that all timestamps are properly recorded."""
        mock_db.get_extraction.return_value = sample_extraction
        
        field = ExtractionField(
            id="field_123",
            extraction_id="ext_123",
            field_name="address",
            field_value="123 Main St",
            confidence=0.88,
        )
        mock_db.get_extraction_field_by_name.return_value = field
        
        now = datetime.now(timezone.utc)
        updated_field = ExtractionField(
            id="field_123",
            extraction_id="ext_123",
            field_name="address",
            field_value="456 Oak Ave",
            original_value="123 Main St",
            confidence=0.88,
            verified=True,
            verified_by="user_123",
            verified_at=now,
            corrected_by="user_123",
            corrected_at=now,
        )
        mock_db.update_extraction_field_correction.return_value = updated_field
        
        response = client.patch(
            "/api/v1/extractions/ext_123/fields/address",
            json={
                "value": "456 Oak Ave",
                "corrected_by": "user_123",
            },
        )
        
        assert response.status_code == 200
        data = response.json()
        assert data["verified_at"] is not None
        assert data["corrected_at"] is not None
        assert data["verified_by"] == "user_123"
        assert data["corrected_by"] == "user_123"


# Tests for required field validation

class TestRequiredFieldValidation:
    """Tests for required field validation."""
    
    @pytest.mark.parametrize("field_name", ["purchase_price", "buyer_name", "seller_name", "address"])
    def test_required_fields_reject_empty(self, client, mock_db, sample_extraction, field_name):
        """Test that all required fields reject empty values."""
        mock_db.get_extraction.return_value = sample_extraction
        
        field = ExtractionField(
            id=f"field_{field_name}",
            extraction_id="ext_123",
            field_name=field_name,
            field_value="some_value",
            confidence=0.90,
        )
        mock_db.get_extraction_field_by_name.return_value = field
        
        response = client.patch(
            f"/api/v1/extractions/ext_123/fields/{field_name}",
            json={
                "value": "",
                "corrected_by": "user_123",
            },
        )
        
        assert response.status_code == 400
        assert field_name in response.json()["detail"]
    
    def test_optional_fields_allow_empty(self, client, mock_db, sample_extraction):
        """Test that optional fields allow empty values."""
        mock_db.get_extraction.return_value = sample_extraction
        
        optional_field_names = [
            "listing_agent_name",
            "buyer_agent_name",
            "lender_name",
            "title_company",
            "parcel_number",
            "legal_description",
            "inclusions",
            "exclusions",
        ]
        
        for field_name in optional_field_names:
            field = ExtractionField(
                id=f"field_{field_name}",
                extraction_id="ext_123",
                field_name=field_name,
                field_value="some_value",
                confidence=0.85,
            )
            mock_db.get_extraction_field_by_name.return_value = field
            
            updated_field = ExtractionField(
                id=f"field_{field_name}",
                extraction_id="ext_123",
                field_name=field_name,
                field_value="",
                original_value="some_value",
                confidence=0.85,
                corrected_by="user_123",
                corrected_at=datetime.now(timezone.utc),
            )
            mock_db.update_extraction_field_correction.return_value = updated_field
            
            response = client.patch(
                f"/api/v1/extractions/ext_123/fields/{field_name}",
                json={
                    "value": "",
                    "corrected_by": "user_123",
                },
            )
            
            assert response.status_code == 200, f"Optional field {field_name} should allow empty values"
