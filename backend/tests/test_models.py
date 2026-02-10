"""Tests for Firestore document models."""
import pytest
from datetime import datetime
from src.models.document import (
    Document,
    DocumentStatus,
    Extraction,
    ExtractionStatus,
    ExtractionField,
    BoundingBox,
    DocumentWithExtraction,
)


class TestBoundingBox:
    """Tests for BoundingBox model."""
    
    def test_bounding_box_creation(self):
        """Test creating a bounding box."""
        bbox = BoundingBox(x=10.5, y=20.3, width=100.0, height=50.0)
        assert bbox.x == 10.5
        assert bbox.y == 20.3
        assert bbox.width == 100.0
        assert bbox.height == 50.0
    
    def test_bounding_box_to_dict(self):
        """Test converting bounding box to dictionary."""
        bbox = BoundingBox(x=10.5, y=20.3, width=100.0, height=50.0)
        result = bbox.to_dict()
        assert result == {"x": 10.5, "y": 20.3, "width": 100.0, "height": 50.0}


class TestDocument:
    """Tests for Document model."""
    
    def test_document_creation(self):
        """Test creating a document."""
        doc = Document(
            filename="test_contract.pdf",
            content_type="application/pdf",
            storage_path="contracts/test_contract.pdf",
            file_size=1024,
            page_count=5,
        )
        assert doc.filename == "test_contract.pdf"
        assert doc.content_type == "application/pdf"
        assert doc.storage_path == "contracts/test_contract.pdf"
        assert doc.status == DocumentStatus.UPLOADED
        assert doc.file_size == 1024
        assert doc.page_count == 5
        assert doc.id is None
        assert isinstance(doc.created_at, datetime)
        assert isinstance(doc.updated_at, datetime)
    
    def test_document_to_firestore_dict(self):
        """Test converting document to Firestore dictionary."""
        doc = Document(
            id="doc123",
            filename="test_contract.pdf",
            content_type="application/pdf",
            storage_path="contracts/test_contract.pdf",
            status=DocumentStatus.PROCESSING,
            file_size=1024,
        )
        result = doc.to_firestore_dict()
        assert result["filename"] == "test_contract.pdf"
        assert result["content_type"] == "application/pdf"
        assert result["storage_path"] == "contracts/test_contract.pdf"
        assert result["status"] == "processing"
        assert result["file_size"] == 1024
        assert "created_at" in result
        assert "updated_at" in result
    
    def test_document_from_firestore_dict(self):
        """Test creating document from Firestore dictionary."""
        data = {
            "filename": "test_contract.pdf",
            "content_type": "application/pdf",
            "storage_path": "contracts/test_contract.pdf",
            "status": "extracted",
            "file_size": 2048,
            "page_count": 10,
            "created_at": datetime.utcnow(),
            "updated_at": datetime.utcnow(),
        }
        doc = Document.from_firestore_dict("doc456", data)
        assert doc.id == "doc456"
        assert doc.filename == "test_contract.pdf"
        assert doc.status == DocumentStatus.EXTRACTED
        assert doc.file_size == 2048
        assert doc.page_count == 10


class TestExtraction:
    """Tests for Extraction model."""
    
    def test_extraction_creation(self):
        """Test creating an extraction."""
        extraction = Extraction(
            document_id="doc123",
            status=ExtractionStatus.IN_PROGRESS,
            overall_confidence=0.85,
        )
        assert extraction.document_id == "doc123"
        assert extraction.status == ExtractionStatus.IN_PROGRESS
        assert extraction.overall_confidence == 0.85
        assert extraction.confidence_scores == {}
        assert extraction.id is None
    
    def test_extraction_with_confidence_scores(self):
        """Test extraction with confidence scores."""
        extraction = Extraction(
            document_id="doc123",
            confidence_scores={"parties": 0.9, "price": 0.8, "dates": 0.95},
            overall_confidence=0.88,
        )
        assert extraction.confidence_scores["parties"] == 0.9
        assert extraction.confidence_scores["price"] == 0.8
        assert extraction.overall_confidence == 0.88
    
    def test_extraction_to_firestore_dict(self):
        """Test converting extraction to Firestore dictionary."""
        extraction = Extraction(
            id="ext123",
            document_id="doc123",
            status=ExtractionStatus.COMPLETED,
            extracted_at=datetime.utcnow(),
            confidence_scores={"parties": 0.9},
            overall_confidence=0.9,
        )
        result = extraction.to_firestore_dict()
        assert result["document_id"] == "doc123"
        assert result["status"] == "completed"
        assert result["confidence_scores"]["parties"] == 0.9
        assert result["overall_confidence"] == 0.9
    
    def test_extraction_from_firestore_dict(self):
        """Test creating extraction from Firestore dictionary."""
        data = {
            "document_id": "doc456",
            "status": "failed",
            "error_message": "OCR failed",
            "confidence_scores": {},
            "overall_confidence": 0.0,
            "created_at": datetime.utcnow(),
            "updated_at": datetime.utcnow(),
        }
        extraction = Extraction.from_firestore_dict("ext456", data)
        assert extraction.id == "ext456"
        assert extraction.document_id == "doc456"
        assert extraction.status == ExtractionStatus.FAILED
        assert extraction.error_message == "OCR failed"


class TestExtractionField:
    """Tests for ExtractionField model."""
    
    def test_extraction_field_creation(self):
        """Test creating an extraction field."""
        field = ExtractionField(
            extraction_id="ext123",
            field_name="buyer_name",
            field_value="John Doe",
            confidence=0.95,
            source_page=1,
        )
        assert field.extraction_id == "ext123"
        assert field.field_name == "buyer_name"
        assert field.field_value == "John Doe"
        assert field.confidence == 0.95
        assert field.source_page == 1
        assert not field.verified
    
    def test_extraction_field_with_bbox(self):
        """Test extraction field with bounding box."""
        bbox = BoundingBox(x=10.0, y=20.0, width=100.0, height=30.0)
        field = ExtractionField(
            extraction_id="ext123",
            field_name="sale_price",
            field_value="$500,000",
            confidence=0.88,
            source_page=2,
            source_bbox=bbox,
        )
        assert field.source_bbox is not None
        assert field.source_bbox.x == 10.0
        assert field.source_bbox.y == 20.0
    
    def test_extraction_field_verified(self):
        """Test verified extraction field."""
        field = ExtractionField(
            extraction_id="ext123",
            field_name="seller_name",
            field_value="Jane Smith",
            confidence=0.75,
            verified=True,
            verified_by="admin@example.com",
            verified_at=datetime.utcnow(),
        )
        assert field.verified is True
        assert field.verified_by == "admin@example.com"
        assert isinstance(field.verified_at, datetime)
    
    def test_extraction_field_to_firestore_dict(self):
        """Test converting extraction field to Firestore dictionary."""
        bbox = BoundingBox(x=10.0, y=20.0, width=100.0, height=30.0)
        field = ExtractionField(
            id="field123",
            extraction_id="ext123",
            field_name="buyer_name",
            field_value="John Doe",
            confidence=0.95,
            source_page=1,
            source_bbox=bbox,
        )
        result = field.to_firestore_dict()
        assert result["extraction_id"] == "ext123"
        assert result["field_name"] == "buyer_name"
        assert result["field_value"] == "John Doe"
        assert result["confidence"] == 0.95
        assert result["source_page"] == 1
        assert result["source_bbox"] == {"x": 10.0, "y": 20.0, "width": 100.0, "height": 30.0}
    
    def test_extraction_field_to_firestore_dict_without_bbox(self):
        """Test converting field without bounding box."""
        field = ExtractionField(
            extraction_id="ext123",
            field_name="notes",
            field_value="Some text",
            confidence=0.5,
        )
        result = field.to_firestore_dict()
        assert "source_bbox" not in result
    
    def test_extraction_field_from_firestore_dict(self):
        """Test creating extraction field from Firestore dictionary."""
        data = {
            "extraction_id": "ext456",
            "field_name": "closing_date",
            "field_value": "2024-12-31",
            "confidence": 0.92,
            "source_page": 3,
            "source_bbox": {"x": 50.0, "y": 100.0, "width": 200.0, "height": 25.0},
            "verified": False,
            "created_at": datetime.utcnow(),
        }
        field = ExtractionField.from_firestore_dict("field456", data)
        assert field.id == "field456"
        assert field.extraction_id == "ext456"
        assert field.field_name == "closing_date"
        assert field.field_value == "2024-12-31"
        assert field.confidence == 0.92
        assert field.source_page == 3
        assert field.source_bbox is not None
        assert field.source_bbox.x == 50.0
    
    def test_extraction_field_from_firestore_dict_without_bbox(self):
        """Test creating field from dict without bounding box."""
        data = {
            "extraction_id": "ext456",
            "field_name": "property_address",
            "field_value": "123 Main St",
            "confidence": 0.88,
            "created_at": datetime.utcnow(),
        }
        field = ExtractionField.from_firestore_dict("field789", data)
        assert field.source_bbox is None


class TestDocumentWithExtraction:
    """Tests for DocumentWithExtraction model."""
    
    def test_document_with_extraction_creation(self):
        """Test creating combined document with extraction."""
        doc = Document(
            id="doc123",
            filename="contract.pdf",
            content_type="application/pdf",
            storage_path="contracts/contract.pdf",
        )
        extraction = Extraction(
            id="ext123",
            document_id="doc123",
            status=ExtractionStatus.COMPLETED,
        )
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
        
        combined = DocumentWithExtraction(
            document=doc,
            extraction=extraction,
            fields=fields,
        )
        assert combined.document.id == "doc123"
        assert combined.extraction.id == "ext123"
        assert len(combined.fields) == 2
        assert combined.fields[0].field_name == "buyer_name"
    
    def test_document_with_extraction_optional_fields(self):
        """Test document with extraction with optional fields."""
        doc = Document(
            filename="contract.pdf",
            content_type="application/pdf",
            storage_path="contracts/contract.pdf",
        )
        combined = DocumentWithExtraction(document=doc)
        assert combined.extraction is None
        assert combined.fields == []
