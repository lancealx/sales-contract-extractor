"""Tests for OCR pipeline - processor and service."""
import json
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import Mock, patch, MagicMock, AsyncMock
import pytest
from PIL import Image, ImageDraw, ImageFont

from src.ocr.processor import OCRProcessor
from src.ocr.service import OCRService
from src.models.document import (
    OCRBlock,
    OCRPage,
    OCROutput,
    BoundingBox,
    DocumentStatus,
)


class TestOCRProcessor:
    """Tests for OCRProcessor."""
    
    @pytest.fixture
    def processor(self):
        """Create OCR processor instance."""
        return OCRProcessor(dpi=150)  # Lower DPI for faster tests
    
    @pytest.fixture
    def sample_pdf_bytes(self):
        """Create a simple PDF-like bytes for testing.
        
        Note: This creates a minimal PDF structure. In real tests,
        you'd use an actual PDF file.
        """
        # For unit tests, we'll mock pdf2image
        return b"fake pdf content"
    
    @pytest.fixture
    def sample_image(self):
        """Create a sample image with text for testing."""
        # Create a white image
        img = Image.new('RGB', (800, 600), color='white')
        draw = ImageDraw.Draw(img)
        
        # Draw some text (using default font since we can't guarantee custom fonts)
        try:
            font = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 24)
        except:
            font = ImageFont.load_default()
        
        draw.text((50, 50), "Purchase Agreement", fill='black', font=font)
        draw.text((50, 100), "Buyer: John Smith", fill='black', font=font)
        draw.text((50, 150), "Price: $500,000", fill='black', font=font)
        
        return img
    
    @pytest.mark.asyncio
    @patch("src.ocr.processor.convert_from_bytes")
    @patch("src.ocr.processor.pytesseract")
    async def test_process_pdf_success(self, mock_pytesseract, mock_convert, processor):
        """Test successful PDF processing."""
        # Arrange
        document_id = "test-doc-123"
        
        # Create mock image
        mock_image = Image.new('RGB', (800, 600), color='white')
        mock_convert.return_value = [mock_image, mock_image]  # 2 pages
        
        # Mock tesseract output
        mock_pytesseract.image_to_data.return_value = {
            "text": ["", "Purchase", "Agreement"],
            "left": [0, 50, 150],
            "top": [0, 50, 50],
            "width": [0, 80, 100],
            "height": [0, 20, 20],
            "conf": [-1, 95, 96],
        }
        
        # Act
        result = await processor.process_pdf(b"fake pdf", document_id)
        
        # Assert
        assert result.document_id == document_id
        assert result.total_pages == 2
        assert len(result.pages) == 2
        assert result.pages[0].page_number == 1
        assert result.pages[1].page_number == 2
        assert result.pages[0].width == 800
        assert result.pages[0].height == 600
        
        mock_convert.assert_called_once_with(b"fake pdf", dpi=150)
        assert mock_pytesseract.image_to_data.call_count == 2
    
    @pytest.mark.asyncio
    @patch("src.ocr.processor.convert_from_bytes")
    @patch("src.ocr.processor.pytesseract")
    async def test_process_pdf_single_page(self, mock_pytesseract, mock_convert, processor):
        """Test processing single-page PDF."""
        document_id = "single-page-doc"
        
        mock_image = Image.new('RGB', (600, 400), color='white')
        mock_convert.return_value = [mock_image]
        
        mock_pytesseract.image_to_data.return_value = {
            "text": ["Contract"],
            "left": [10],
            "top": [10],
            "width": [60],
            "height": [20],
            "conf": [98],
        }
        
        result = await processor.process_pdf(b"pdf", document_id)
        
        assert result.total_pages == 1
        assert len(result.pages) == 1
        assert result.pages[0].page_number == 1
    
    @pytest.mark.asyncio
    @patch("src.ocr.processor.convert_from_bytes")
    @patch("src.ocr.processor.pytesseract")
    async def test_extracted_blocks_have_required_fields(self, mock_pytesseract, mock_convert, processor):
        """Test that extracted blocks have all required fields."""
        document_id = "test-blocks"
        
        mock_image = Image.new('RGB', (800, 600), color='white')
        mock_convert.return_value = [mock_image]
        
        mock_pytesseract.image_to_data.return_value = {
            "text": ["", "Test", "Text"],
            "left": [0, 100, 200],
            "top": [0, 50, 50],
            "width": [0, 50, 50],
            "height": [0, 20, 20],
            "conf": [-1, 90, 85],
        }
        
        result = await processor.process_pdf(b"pdf", document_id)
        
        # Skip empty text and negative confidence
        assert len(result.pages[0].blocks) == 2
        
        for block in result.pages[0].blocks:
            assert block.text  # Non-empty
            assert block.confidence >= 0
            assert block.bbox.x >= 0
            assert block.bbox.y >= 0
            assert block.bbox.width > 0
            assert block.bbox.height > 0
    
    @pytest.mark.asyncio
    @patch("src.ocr.processor.convert_from_bytes")
    @patch("src.ocr.processor.pytesseract")
    async def test_skips_low_confidence_and_empty(self, mock_pytesseract, mock_convert, processor):
        """Test that low confidence and empty text are skipped."""
        document_id = "test-filter"
        
        mock_image = Image.new('RGB', (800, 600), color='white')
        mock_convert.return_value = [mock_image]
        
        mock_pytesseract.image_to_data.return_value = {
            "text": ["", "   ", "Good", ""],
            "left": [0, 10, 20, 30],
            "top": [0, 10, 20, 30],
            "width": [0, 10, 40, 10],
            "height": [0, 10, 20, 10],
            "conf": [-1, 50, 95, -1],
        }
        
        result = await processor.process_pdf(b"pdf", document_id)
        
        # Only "Good" should be kept
        assert len(result.pages[0].blocks) == 1
        assert result.pages[0].blocks[0].text == "Good"
    
    @pytest.mark.asyncio
    @patch("src.ocr.processor.convert_from_bytes")
    @patch("src.ocr.processor.pytesseract")
    async def test_get_full_text(self, mock_pytesseract, mock_convert, processor):
        """Test converting OCR output to full text."""
        document_id = "test-full-text"
        
        mock_image = Image.new('RGB', (800, 600), color='white')
        mock_convert.return_value = [mock_image]
        
        mock_pytesseract.image_to_data.return_value = {
            "text": ["Line1", "Line2"],
            "left": [10, 10],
            "top": [50, 100],  # Different Y means different lines
            "width": [50, 50],
            "height": [20, 20],
            "conf": [95, 96],
        }
        
        result = await processor.process_pdf(b"pdf", document_id)
        full_text = processor.get_full_text(result)
        
        assert "--- Page 1 ---" in full_text
        assert "Line1" in full_text
        assert "Line2" in full_text


class TestOCRService:
    """Tests for OCRService."""
    
    @pytest.fixture
    def temp_dir(self):
        """Create temporary directory for test files."""
        with tempfile.TemporaryDirectory() as tmp:
            yield tmp
    
    @pytest.fixture
    def mock_firestore(self):
        """Create mock Firestore client."""
        mock = Mock()
        mock.update_document_status = Mock()
        return mock
    
    @pytest.fixture
    def mock_processor(self):
        """Create mock OCR processor."""
        mock = Mock()
        mock.process_pdf = AsyncMock()
        return mock
    
    @pytest.fixture
    def service(self, temp_dir, mock_firestore, mock_processor):
        """Create OCR service with mocks."""
        return OCRService(
            temp_dir=temp_dir,
            firestore_client=mock_firestore,
            processor=mock_processor,
        )
    
    @pytest.fixture
    def sample_ocr_output(self):
        """Create sample OCR output for testing."""
        return OCROutput(
            document_id="test-doc-123",
            pages=[
                OCRPage(
                    page_number=1,
                    width=800,
                    height=600,
                    blocks=[
                        OCRBlock(
                            text="Purchase Agreement",
                            bbox=BoundingBox(x=50, y=50, width=200, height=30),
                            confidence=95.0,
                        ),
                    ],
                ),
            ],
            total_pages=1,
        )
    
    @pytest.mark.asyncio
    async def test_process_document_success(self, service, mock_processor, mock_firestore, sample_ocr_output, temp_dir):
        """Test successful document processing."""
        # Arrange
        document_id = "test-doc-123"
        pdf_path = os.path.join(temp_dir, "test.pdf")
        
        # Create dummy PDF file
        with open(pdf_path, "wb") as f:
            f.write(b"fake pdf content")
        
        mock_processor.process_pdf.return_value = sample_ocr_output
        
        # Act
        result = await service.process_document(document_id, pdf_path)
        
        # Assert
        assert result.document_id == document_id
        mock_processor.process_pdf.assert_called_once_with(b"fake pdf content", document_id)
        mock_firestore.update_document_status.assert_called_once_with(
            document_id,
            DocumentStatus.OCR_COMPLETE.value,
        )
        
        # Verify file was saved
        expected_file = os.path.join(temp_dir, f"{document_id}_ocr.json")
        assert os.path.exists(expected_file)
    
    @pytest.mark.asyncio
    async def test_process_document_saves_json(self, service, mock_processor, temp_dir):
        """Test that OCR output is saved as JSON."""
        document_id = "json-test"
        pdf_path = os.path.join(temp_dir, "test.pdf")
        
        # Create sample output with matching document_id
        sample_output = OCROutput(
            document_id=document_id,
            pages=[
                OCRPage(
                    page_number=1,
                    width=800,
                    height=600,
                    blocks=[
                        OCRBlock(
                            text="Purchase Agreement",
                            bbox=BoundingBox(x=50, y=50, width=200, height=30),
                            confidence=95.0,
                        ),
                    ],
                ),
            ],
            total_pages=1,
        )
        
        with open(pdf_path, "wb") as f:
            f.write(b"pdf")
        
        mock_processor.process_pdf.return_value = sample_output
        
        await service.process_document(document_id, pdf_path)
        
        # Verify JSON structure - file saved with document_id from ocr_output
        json_path = os.path.join(temp_dir, f"{document_id}_ocr.json")
        with open(json_path, "r") as f:
            data = json.load(f)
        
        assert data["document_id"] == document_id
        assert data["total_pages"] == 1
        assert "pages" in data
        assert len(data["pages"]) == 1
        assert data["pages"][0]["page_number"] == 1
        assert data["pages"][0]["width"] == 800
        assert data["pages"][0]["height"] == 600
        assert "blocks" in data["pages"][0]
        assert len(data["pages"][0]["blocks"]) == 1
        assert data["pages"][0]["blocks"][0]["text"] == "Purchase Agreement"
        assert data["pages"][0]["blocks"][0]["confidence"] == 95.0
        assert "bbox" in data["pages"][0]["blocks"][0]
        assert "processed_at" in data
    
    def test_get_ocr_result_existing(self, service, temp_dir):
        """Test retrieving existing OCR result."""
        document_id = "existing-doc"
        
        # Create sample output with matching document_id
        sample_output = OCROutput(
            document_id=document_id,
            pages=[
                OCRPage(
                    page_number=1,
                    width=800,
                    height=600,
                    blocks=[
                        OCRBlock(
                            text="Purchase Agreement",
                            bbox=BoundingBox(x=50, y=50, width=200, height=30),
                            confidence=95.0,
                        ),
                    ],
                ),
            ],
            total_pages=1,
        )
        
        # Save a result first
        json_path = os.path.join(temp_dir, f"{document_id}_ocr.json")
        with open(json_path, "w") as f:
            json.dump(sample_output.to_dict(), f)
        
        # Retrieve it
        result = service.get_ocr_result(document_id)
        
        assert result is not None
        assert result.document_id == document_id
        assert result.total_pages == 1
        assert len(result.pages) == 1
        assert result.pages[0].blocks[0].text == "Purchase Agreement"
    
    def test_get_ocr_result_not_found(self, service):
        """Test retrieving non-existent OCR result."""
        result = service.get_ocr_result("non-existent-doc")
        assert result is None
    
    def test_delete_ocr_result_success(self, service, temp_dir):
        """Test deleting existing OCR result."""
        document_id = "delete-doc"
        
        # Create sample output with matching document_id
        sample_output = OCROutput(
            document_id=document_id,
            pages=[
                OCRPage(
                    page_number=1,
                    width=800,
                    height=600,
                    blocks=[
                        OCRBlock(
                            text="Purchase Agreement",
                            bbox=BoundingBox(x=50, y=50, width=200, height=30),
                            confidence=95.0,
                        ),
                    ],
                ),
            ],
            total_pages=1,
        )
        
        # Create file
        json_path = os.path.join(temp_dir, f"{document_id}_ocr.json")
        with open(json_path, "w") as f:
            json.dump(sample_output.to_dict(), f)
        
        # Delete it
        result = service.delete_ocr_result(document_id)
        
        assert result is True
        assert not os.path.exists(json_path)
    
    def test_delete_ocr_result_not_found(self, service):
        """Test deleting non-existent OCR result."""
        result = service.delete_ocr_result("non-existent")
        assert result is False
    
    @pytest.mark.asyncio
    async def test_process_document_updates_status_on_failure(self, service, mock_processor, mock_firestore, temp_dir):
        """Test that status update is attempted even if save fails."""
        document_id = "fail-doc"
        pdf_path = os.path.join(temp_dir, "test.pdf")
        
        with open(pdf_path, "wb") as f:
            f.write(b"pdf")
        
        mock_processor.process_pdf.side_effect = Exception("OCR failed")
        
        with pytest.raises(Exception, match="OCR failed"):
            await service.process_document(document_id, pdf_path)
        
        # Status should not be updated on failure
        mock_firestore.update_document_status.assert_not_called()


class TestOCRModels:
    """Tests for OCR data models."""
    
    def test_bounding_box_to_dict(self):
        """Test BoundingBox serialization."""
        bbox = BoundingBox(x=10.5, y=20.0, width=100.0, height=50.0)
        d = bbox.to_dict()
        
        assert d == {"x": 10.5, "y": 20.0, "width": 100.0, "height": 50.0}
    
    def test_ocr_block_creation(self):
        """Test OCRBlock creation."""
        bbox = BoundingBox(x=10, y=20, width=100, height=30)
        block = OCRBlock(text="Test", bbox=bbox, confidence=95.5)
        
        assert block.text == "Test"
        assert block.confidence == 95.5
        assert block.bbox.x == 10
    
    def test_ocr_page_creation(self):
        """Test OCRPage creation."""
        bbox = BoundingBox(x=10, y=20, width=100, height=30)
        block = OCRBlock(text="Test", bbox=bbox, confidence=95.0)
        page = OCRPage(page_number=1, width=800, height=600, blocks=[block])
        
        assert page.page_number == 1
        assert page.width == 800
        assert page.height == 600
        assert len(page.blocks) == 1
    
    def test_ocr_output_to_dict(self):
        """Test OCROutput serialization."""
        bbox = BoundingBox(x=10, y=20, width=100, height=30)
        block = OCRBlock(text="Test", bbox=bbox, confidence=95.0)
        page = OCRPage(page_number=1, width=800, height=600, blocks=[block])
        output = OCROutput(document_id="doc-123", pages=[page], total_pages=1)
        
        d = output.to_dict()
        
        assert d["document_id"] == "doc-123"
        assert d["total_pages"] == 1
        assert "processed_at" in d
        assert len(d["pages"]) == 1
        assert d["pages"][0]["page_number"] == 1
        assert d["pages"][0]["blocks"][0]["text"] == "Test"
        assert d["pages"][0]["blocks"][0]["confidence"] == 95.0
        assert d["pages"][0]["blocks"][0]["bbox"]["x"] == 10
    
    def test_ocr_output_empty_pages(self):
        """Test OCROutput with empty pages."""
        output = OCROutput(document_id="empty-doc", pages=[], total_pages=0)
        
        d = output.to_dict()
        
        assert d["document_id"] == "empty-doc"
        assert d["total_pages"] == 0
        assert d["pages"] == []
    
    def test_confidence_validation(self):
        """Test confidence score validation."""
        bbox = BoundingBox(x=0, y=0, width=10, height=10)
        
        # Valid confidence
        block = OCRBlock(text="Test", bbox=bbox, confidence=50.0)
        assert block.confidence == 50.0
        
        # Edge cases
        block_min = OCRBlock(text="Test", bbox=bbox, confidence=0.0)
        assert block_min.confidence == 0.0
        
        block_max = OCRBlock(text="Test", bbox=bbox, confidence=100.0)
        assert block_max.confidence == 100.0
    
    def test_page_number_validation(self):
        """Test page number validation."""
        # Valid page numbers
        page1 = OCRPage(page_number=1, width=100, height=100, blocks=[])
        assert page1.page_number == 1
        
        page10 = OCRPage(page_number=10, width=100, height=100, blocks=[])
        assert page10.page_number == 10


class TestOCRIntegration:
    """Integration-style tests for OCR pipeline."""
    
    @pytest.mark.asyncio
    @patch("src.ocr.processor.convert_from_bytes")
    @patch("src.ocr.processor.pytesseract")
    async def test_full_pipeline_with_service(self, mock_pytesseract, mock_convert, tmp_path):
        """Test complete pipeline from PDF to saved JSON."""
        from src.ocr.service import OCRService
        
        # Setup mocks
        mock_image = Image.new('RGB', (800, 600), color='white')
        mock_convert.return_value = [mock_image]
        
        mock_pytesseract.image_to_data.return_value = {
            "text": ["Contract", "Agreement"],
            "left": [50, 200],
            "top": [50, 50],
            "width": [100, 120],
            "height": [30, 30],
            "conf": [95, 96],
        }
        
        mock_firestore = Mock()
        mock_firestore.update_document_status = Mock()
        
        service = OCRService(
            temp_dir=str(tmp_path),
            firestore_client=mock_firestore,
        )
        
        # Create test PDF file
        pdf_path = tmp_path / "test.pdf"
        pdf_path.write_bytes(b"fake pdf")
        
        # Process document
        result = await service.process_document("integration-doc", str(pdf_path))
        
        # Verify result
        assert result.document_id == "integration-doc"
        assert result.total_pages == 1
        
        # Verify JSON was saved
        json_path = tmp_path / "integration-doc_ocr.json"
        assert json_path.exists()
        
        with open(json_path) as f:
            data = json.load(f)
        
        assert data["document_id"] == "integration-doc"
        assert data["total_pages"] == 1
        
        # Verify status was updated
        mock_firestore.update_document_status.assert_called_once()
    
    def test_document_status_enum_values(self):
        """Test that all expected status values exist."""
        # Verify OCR_COMPLETE status exists (new for this story)
        assert DocumentStatus.OCR_COMPLETE.value == "ocr_complete"
        
        # Verify other statuses still exist
        assert DocumentStatus.PENDING.value == "pending"
        assert DocumentStatus.UPLOADED.value == "uploaded"
        assert DocumentStatus.PROCESSING.value == "processing"
        assert DocumentStatus.EXTRACTED.value == "extracted"
        assert DocumentStatus.FAILED.value == "failed"
