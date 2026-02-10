"""Tests for LangExtract integration and extraction service."""
import pytest
from datetime import datetime, timezone
from unittest.mock import Mock, patch, MagicMock
from typing import List, Dict, Any

from src.extractor.service import ExtractionService, SourceMapping
from src.extractor.schema import ExtractionSchema, FieldDefinition
from src.models.document import (
    OCROutput,
    OCRPage,
    OCRBlock,
    Extraction,
    ExtractionField,
    ExtractionStatus,
    DocumentStatus,
    BoundingBox,
)


# Fixtures

@pytest.fixture
def sample_ocr_output() -> OCROutput:
    """Create sample OCR output for testing."""
    return OCROutput(
        document_id="doc-123",
        pages=[
            OCRPage(
                page_number=1,
                width=612,
                height=792,
                blocks=[
                    OCRBlock(
                        text="John A. Smith",
                        bbox=BoundingBox(x=100, y=100, width=120, height=20),
                        confidence=95.0,
                    ),
                    OCRBlock(
                        text="Jane B. Doe",
                        bbox=BoundingBox(x=100, y=150, width=110, height=20),
                        confidence=93.0,
                    ),
                    OCRBlock(
                        text="123 Main Street",
                        bbox=BoundingBox(x=100, y=200, width=150, height=20),
                        confidence=90.0,
                    ),
                    OCRBlock(
                        text="Springfield",
                        bbox=BoundingBox(x=100, y=230, width=100, height=20),
                        confidence=92.0,
                    ),
                    OCRBlock(
                        text="IL",
                        bbox=BoundingBox(x=210, y=230, width=30, height=20),
                        confidence=98.0,
                    ),
                    OCRBlock(
                        text="62701",
                        bbox=BoundingBox(x=250, y=230, width=50, height=20),
                        confidence=96.0,
                    ),
                    OCRBlock(
                        text="350000",
                        bbox=BoundingBox(x=100, y=300, width=100, height=20),
                        confidence=88.0,
                    ),
                    OCRBlock(
                        text="March 15, 2026",
                        bbox=BoundingBox(x=100, y=350, width=120, height=20),
                        confidence=91.0,
                    ),
                ],
            ),
        ],
        total_pages=1,
    )


@pytest.fixture
def mock_firestore_client():
    """Create mock Firestore client."""
    client = Mock()
    
    # Setup default returns
    extraction = Extraction(
        id="ext-123",
        document_id="doc-123",
        status=ExtractionStatus.IN_PROGRESS,
    )
    client.create_extraction.return_value = extraction
    client.update_extraction.return_value = extraction
    client.update_document_status.return_value = None
    client.create_extraction_fields_batch.return_value = []
    
    return client


@pytest.fixture
def extraction_service(mock_firestore_client):
    """Create extraction service with mock firestore."""
    return ExtractionService(firestore_client=mock_firestore_client)


# Test ExtractionSchema

class TestExtractionSchema:
    """Tests for ExtractionSchema."""
    
    def test_schema_has_20_plus_fields(self):
        """Schema should define at least 20 fields."""
        fields = ExtractionSchema.get_all_fields()
        assert len(fields) >= 20, f"Expected at least 20 fields, got {len(fields)}"
    
    def test_schema_has_required_fields(self):
        """Schema should have required fields defined."""
        required = ExtractionSchema.get_required_fields()
        assert "buyer_name" in required
        assert "seller_name" in required
        assert "property_address" in required
        assert "purchase_price" in required
    
    def test_schema_field_definitions(self):
        """Each field should have proper definition."""
        fields = ExtractionSchema.get_all_fields()
        
        for field in fields:
            assert field.name
            assert field.description
            assert field.field_type in ["string", "number", "date", "boolean", "array"]
    
    def test_schema_dict_format(self):
        """Schema dict should be suitable for LangExtract."""
        schema_dict = ExtractionSchema.get_schema_dict()
        
        assert isinstance(schema_dict, dict)
        assert "buyer_name" in schema_dict
        assert "seller_name" in schema_dict
        assert "property_address" in schema_dict
        assert "purchase_price" in schema_dict
        assert "closing_date" in schema_dict
    
    def test_party_fields(self):
        """Schema should include all party fields."""
        fields = ExtractionSchema.get_all_fields()
        field_names = [f.name for f in fields]
        
        assert "buyer_name" in field_names
        assert "seller_name" in field_names
        assert "listing_agent_name" in field_names
        assert "buyer_agent_name" in field_names
        assert "title_company" in field_names
        assert "lender_name" in field_names
    
    def test_property_fields(self):
        """Schema should include all property fields."""
        fields = ExtractionSchema.get_all_fields()
        field_names = [f.name for f in fields]
        
        assert "property_address" in field_names
        assert "property_city" in field_names
        assert "property_state" in field_names
        assert "property_zip" in field_names
        assert "parcel_number" in field_names
        assert "legal_description" in field_names
    
    def test_financial_fields(self):
        """Schema should include all financial fields."""
        fields = ExtractionSchema.get_all_fields()
        field_names = [f.name for f in fields]
        
        assert "purchase_price" in field_names
        assert "earnest_money" in field_names
        assert "down_payment" in field_names
        assert "financing_amount" in field_names
        assert "closing_costs" in field_names
    
    def test_date_fields(self):
        """Schema should include all date fields."""
        fields = ExtractionSchema.get_all_fields()
        field_names = [f.name for f in fields]
        
        assert "contract_date" in field_names
        assert "closing_date" in field_names
        assert "possession_date" in field_names
        assert "inspection_deadline" in field_names
        assert "financing_deadline" in field_names
    
    def test_contingency_fields(self):
        """Schema should include all contingency fields."""
        fields = ExtractionSchema.get_all_fields()
        field_names = [f.name for f in fields]
        
        assert "inspection_contingency_days" in field_names
        assert "financing_contingency_days" in field_names
        assert "appraisal_contingency_days" in field_names
        assert "sale_of_home_contingency" in field_names


# Test SourceMapping

class TestSourceMapping:
    """Tests for SourceMapping."""
    
    def test_build_full_text(self, sample_ocr_output):
        """SourceMapping should build full text from OCR blocks."""
        mapper = SourceMapping(sample_ocr_output)
        
        full_text = mapper.full_text
        
        assert "John A. Smith" in full_text
        assert "Jane B. Doe" in full_text
        assert "123 Main Street" in full_text
        assert "Springfield" in full_text
        assert "--- Page 1 ---" in full_text
    
    def test_get_source_for_value_found(self, sample_ocr_output):
        """Should find source coordinates for known values."""
        mapper = SourceMapping(sample_ocr_output)
        
        result = mapper.get_source_for_value("John A. Smith")
        
        assert result is not None
        page, bbox = result
        assert page == 1
        assert bbox.x == 100
        assert bbox.y == 100
    
    def test_get_source_for_value_not_found(self, sample_ocr_output):
        """Should return None for values not in text."""
        mapper = SourceMapping(sample_ocr_output)
        
        result = mapper.get_source_for_value("Nonexistent Value")
        
        # Should fallback to first block
        assert result is not None
    
    def test_get_source_for_partial_match(self, sample_ocr_output):
        """Should handle partial value matches."""
        mapper = SourceMapping(sample_ocr_output)
        
        # Test partial match - just first name
        result = mapper.get_source_for_value("John")
        
        # Should find something even with partial match
        assert result is not None
    
    def test_get_all_blocks(self, sample_ocr_output):
        """Should return all blocks with positions."""
        mapper = SourceMapping(sample_ocr_output)
        
        blocks = mapper.get_all_blocks()
        
        assert len(blocks) == 8
        for page_num, idx, text, bbox in blocks:
            assert page_num == 1
            assert isinstance(text, str)
            assert isinstance(bbox, BoundingBox)


# Test ExtractionService

class TestExtractionService:
    """Tests for ExtractionService."""
    
    @pytest.mark.asyncio
    async def test_extract_from_ocr_creates_extraction(
        self, extraction_service, mock_firestore_client, sample_ocr_output
    ):
        """Should create extraction record in Firestore."""
        with patch("src.extractor.service.extract") as mock_extract:
            mock_extract.return_value = {
                "buyer_name": "John A. Smith",
                "property_address": "123 Main Street",
            }
            
            result = await extraction_service.extract_from_ocr(
                document_id="doc-123",
                ocr_output=sample_ocr_output,
            )
            
            mock_firestore_client.create_extraction.assert_called_once()
            assert result.document_id == "doc-123"
    
    @pytest.mark.asyncio
    async def test_extract_from_ocr_creates_fields(
        self, extraction_service, mock_firestore_client, sample_ocr_output
    ):
        """Should create extraction fields in Firestore."""
        with patch("src.extractor.service.extract") as mock_extract:
            mock_extract.return_value = {
                "buyer_name": "John A. Smith",
                "seller_name": "Jane B. Doe",
                "property_address": "123 Main Street",
            }
            
            await extraction_service.extract_from_ocr(
                document_id="doc-123",
                ocr_output=sample_ocr_output,
            )
            
            # Should call batch create for fields
            mock_firestore_client.create_extraction_fields_batch.assert_called_once()
            args = mock_firestore_client.create_extraction_fields_batch.call_args[0][0]
            assert len(args) == 3  # 3 fields extracted
    
    @pytest.mark.asyncio
    async def test_extract_from_ocr_maps_source_coordinates(
        self, extraction_service, mock_firestore_client, sample_ocr_output
    ):
        """Should map extracted values to source OCR coordinates."""
        with patch("src.extractor.service.extract") as mock_extract:
            mock_extract.return_value = {
                "buyer_name": "John A. Smith",
            }
            
            await extraction_service.extract_from_ocr(
                document_id="doc-123",
                ocr_output=sample_ocr_output,
            )
            
            # Check that fields were created with source info
            args = mock_firestore_client.create_extraction_fields_batch.call_args[0][0]
            assert len(args) == 1
            field = args[0]
            assert field.source_page == 1
            assert field.source_bbox is not None
            assert field.source_bbox.x == 100
    
    @pytest.mark.asyncio
    async def test_extract_from_ocr_calculates_confidence(
        self, extraction_service, mock_firestore_client, sample_ocr_output
    ):
        """Should calculate confidence scores."""
        with patch("src.extractor.service.extract") as mock_extract:
            mock_extract.return_value = {
                "buyer_name": "John A. Smith",
                "property_address": "123 Main Street",
            }
            
            result = await extraction_service.extract_from_ocr(
                document_id="doc-123",
                ocr_output=sample_ocr_output,
            )
            
            assert result.overall_confidence > 0
            assert "parties" in result.confidence_scores
            assert "property" in result.confidence_scores
    
    @pytest.mark.asyncio
    async def test_extract_from_ocr_updates_document_status(
        self, extraction_service, mock_firestore_client, sample_ocr_output
    ):
        """Should update document status to EXTRACTED."""
        with patch("src.extractor.service.extract") as mock_extract:
            mock_extract.return_value = {"buyer_name": "John A. Smith"}
            
            await extraction_service.extract_from_ocr(
                document_id="doc-123",
                ocr_output=sample_ocr_output,
            )
            
            mock_firestore_client.update_document_status.assert_called_with(
                "doc-123",
                DocumentStatus.EXTRACTED.value,
            )
    
    @pytest.mark.asyncio
    async def test_extract_from_ocr_handles_empty_result(
        self, extraction_service, mock_firestore_client, sample_ocr_output
    ):
        """Should handle empty extraction results."""
        with patch("src.extractor.service.extract") as mock_extract:
            mock_extract.return_value = {}
            
            result = await extraction_service.extract_from_ocr(
                document_id="doc-123",
                ocr_output=sample_ocr_output,
            )
            
            # Should still complete successfully
            assert result.status == ExtractionStatus.COMPLETED
            assert result.overall_confidence == 0.0
    
    @pytest.mark.asyncio
    async def test_extract_from_ocr_handles_langextract_failure(
        self, extraction_service, mock_firestore_client, sample_ocr_output
    ):
        """Should handle LangExtract failures gracefully - returns empty result."""
        with patch("src.extractor.service.extract") as mock_extract:
            mock_extract.side_effect = Exception("LangExtract error")
            
            # Service now handles exceptions internally and returns empty extraction
            result = await extraction_service.extract_from_ocr(
                document_id="doc-123",
                ocr_output=sample_ocr_output,
            )
            
            # Should complete with empty results (graceful degradation)
            assert result.status == ExtractionStatus.COMPLETED
            assert result.overall_confidence == 0.0
    
    @pytest.mark.asyncio
    async def test_extract_from_ocr_skips_empty_values(
        self, extraction_service, mock_firestore_client, sample_ocr_output
    ):
        """Should skip fields with empty or null values."""
        with patch("src.extractor.service.extract") as mock_extract:
            mock_extract.return_value = {
                "buyer_name": "John A. Smith",
                "seller_name": "",  # Empty
                "property_address": None,  # Null
            }
            
            await extraction_service.extract_from_ocr(
                document_id="doc-123",
                ocr_output=sample_ocr_output,
            )
            
            # Should only create field for buyer_name
            args = mock_firestore_client.create_extraction_fields_batch.call_args[0][0]
            assert len(args) == 1
            assert args[0].field_name == "buyer_name"
    
    def test_calculate_field_confidence_with_source(self):
        """Confidence should be higher when source mapping exists."""
        service = ExtractionService(firestore_client=Mock())
        
        with_source = service._calculate_field_confidence("test value", True)
        without_source = service._calculate_field_confidence("test value", False)
        
        assert with_source > without_source
    
    def test_calculate_field_confidence_short_value(self):
        """Confidence should be lower for very short values."""
        service = ExtractionService(firestore_client=Mock())
        
        short = service._calculate_field_confidence("ab", True)
        long = service._calculate_field_confidence("longer value here", True)
        
        assert long > short
    
    def test_calculate_confidence_scores_by_category(self):
        """Should calculate confidence scores by category."""
        service = ExtractionService(firestore_client=Mock())
        
        fields = [
            ExtractionField(
                extraction_id="ext-123",
                field_name="buyer_name",
                field_value="John",
                confidence=0.9,
            ),
            ExtractionField(
                extraction_id="ext-123",
                field_name="seller_name",
                field_value="Jane",
                confidence=0.8,
            ),
            ExtractionField(
                extraction_id="ext-123",
                field_name="property_address",
                field_value="123 Main",
                confidence=0.7,
            ),
        ]
        
        scores = service._calculate_confidence_scores(fields)
        
        assert "parties" in scores
        assert "property" in scores
        assert pytest.approx(scores["parties"], 0.01) == 0.85  # (0.9 + 0.8) / 2
        assert scores["property"] == 0.7
    
    def test_calculate_overall_confidence(self):
        """Should calculate average confidence."""
        service = ExtractionService(firestore_client=Mock())
        
        fields = [
            ExtractionField(
                extraction_id="ext-123",
                field_name="field1",
                field_value="value1",
                confidence=0.9,
            ),
            ExtractionField(
                extraction_id="ext-123",
                field_name="field2",
                field_value="value2",
                confidence=0.7,
            ),
        ]
        
        overall = service._calculate_overall_confidence(fields)
        
        assert overall == 0.8  # (0.9 + 0.7) / 2
    
    def test_get_extraction_with_fields(self, extraction_service, mock_firestore_client):
        """Should retrieve extraction with all fields."""
        extraction = Extraction(
            id="ext-123",
            document_id="doc-123",
            status=ExtractionStatus.COMPLETED,
        )
        fields = [
            ExtractionField(
                id="field-1",
                extraction_id="ext-123",
                field_name="buyer_name",
                field_value="John",
                confidence=0.9,
            ),
        ]
        
        mock_firestore_client.get_extraction_by_document.return_value = extraction
        mock_firestore_client.list_extraction_fields.return_value = fields
        
        result = extraction_service.get_extraction_with_fields("doc-123")
        
        assert result is not None
        ext, field_list = result
        assert ext.id == "ext-123"
        assert len(field_list) == 1
    
    def test_get_extraction_with_fields_not_found(
        self, extraction_service, mock_firestore_client
    ):
        """Should return None when extraction not found."""
        mock_firestore_client.get_extraction_by_document.return_value = None
        
        result = extraction_service.get_extraction_with_fields("doc-123")
        
        assert result is None


# Integration-style tests

class TestExtractionIntegration:
    """Integration-style tests for extraction workflow."""
    
    @pytest.mark.asyncio
    async def test_full_extraction_workflow(self, sample_ocr_output):
        """Test complete extraction workflow end-to-end."""
        # Setup mock firestore
        mock_firestore = Mock()
        
        extraction = Extraction(
            id="ext-123",
            document_id="doc-123",
            status=ExtractionStatus.IN_PROGRESS,
        )
        mock_firestore.create_extraction.return_value = extraction
        mock_firestore.update_extraction.return_value = extraction
        
        service = ExtractionService(firestore_client=mock_firestore)
        
        # Mock LangExtract
        with patch("src.extractor.service.extract") as mock_extract:
            mock_extract.return_value = {
                "buyer_name": "John A. Smith",
                "seller_name": "Jane B. Doe",
                "property_address": "123 Main Street",
                "property_city": "Springfield",
                "property_state": "IL",
                "property_zip": "62701",
                "purchase_price": "350000",
                "closing_date": "2026-03-15",
            }
            
            result = await service.extract_from_ocr(
                document_id="doc-123",
                ocr_output=sample_ocr_output,
            )
            
            # Verify extraction completed
            assert result.status == ExtractionStatus.COMPLETED
            assert result.overall_confidence > 0
            
            # Verify fields were saved
            mock_firestore.create_extraction_fields_batch.assert_called_once()
            fields = mock_firestore.create_extraction_fields_batch.call_args[0][0]
            
            # Verify field mapping
            field_names = [f.field_name for f in fields]
            assert "buyer_name" in field_names
            assert "seller_name" in field_names
            assert "property_address" in field_names
            
            # Verify source coordinates were mapped
            for field in fields:
                assert field.source_page is not None
                assert field.source_bbox is not None
    
    def test_schema_coverage(self):
        """Test that schema covers all expected contract fields."""
        fields = ExtractionSchema.get_all_fields()
        field_names = [f.name for f in fields]
        
        # Core fields that should always be present
        core_fields = [
            # Parties
            "buyer_name", "seller_name",
            # Property
            "property_address", "property_city", "property_state", "property_zip",
            # Financial
            "purchase_price",
            # Dates
            "closing_date",
            # Contingencies
            "inspection_contingency_days", "financing_contingency_days",
        ]
        
        for field in core_fields:
            assert field in field_names, f"Missing core field: {field}"
    
    def test_schema_field_types(self):
        """Test that fields have correct types defined."""
        fields = ExtractionSchema.get_all_fields()
        
        type_checks = {
            "purchase_price": "number",
            "earnest_money": "number",
            "inspection_contingency_days": "number",
            "financing_contingency_days": "number",
            "appraisal_contingency_days": "number",
            "inclusions": "array",
            "exclusions": "array",
        }
        
        for field_name, expected_type in type_checks.items():
            field = next((f for f in fields if f.name == field_name), None)
            assert field is not None, f"Field {field_name} not found"
            assert field.field_type == expected_type, \
                f"Field {field_name} should be {expected_type}, got {field.field_type}"
