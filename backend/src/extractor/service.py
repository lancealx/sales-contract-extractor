"""Extraction service for processing OCR output through LangExtract."""
import structlog
from typing import Dict, Any, List, Optional, Tuple
from datetime import datetime, timezone

from src.models.document import (
    OCROutput,
    OCRBlock,
    OCRPage,
    Extraction,
    ExtractionField,
    ExtractionStatus,
    DocumentStatus,
    BoundingBox,
)
from src.extractor.schema import ExtractionSchema
from src.db.firestore_client import FirestoreClient, get_firestore_client

# Import langextract with fallback for testing
try:
    from langextract import extract  # type: ignore[import-not-found]
except ImportError:
    from src.langextract import extract


logger = structlog.get_logger()


class SourceMapping:
    """Maps extracted values back to source OCR blocks."""
    
    def __init__(self, ocr_output: OCROutput):
        """Initialize with OCR output.
        
        Args:
            ocr_output: OCR output containing text blocks with bounding boxes
        """
        self.ocr_output = ocr_output
        self.full_text = self._build_full_text()
        self.text_index_map = self._build_index_map()
    
    def _build_full_text(self) -> str:
        """Build full text from OCR blocks with position tracking."""
        lines: List[str] = []
        for page in self.ocr_output.pages:
            lines.append(f"--- Page {page.page_number} ---")
            sorted_blocks = sorted(page.blocks, key=lambda b: (b.bbox.y, b.bbox.x))
            
            current_line: List[str] = []
            current_y: float = -1
            line_threshold: float = 10.0
            
            for block in sorted_blocks:
                if current_y < 0 or abs(block.bbox.y - current_y) < line_threshold:
                    current_line.append(block.text)
                    current_y = block.bbox.y
                else:
                    lines.append(" ".join(current_line))
                    current_line = [block.text]
                    current_y = block.bbox.y
            
            if current_line:
                lines.append(" ".join(current_line))
            lines.append("")
        
        return "\n".join(lines)
    
    def _build_index_map(self) -> List[Tuple[int, int, int, int, BoundingBox]]:
        """Build index mapping from text position to (page, block_index, bbox).
        
        Returns list of (start_pos, end_pos, page_num, block_index, bbox)
        """
        index_map: List[Tuple[int, int, int, int, BoundingBox]] = []
        current_pos = 0
        
        for page in self.ocr_output.pages:
            for block_idx, block in enumerate(page.blocks):
                text = block.text
                start_pos = self.full_text.find(text, current_pos)
                if start_pos >= 0:
                    end_pos = start_pos + len(text)
                    index_map.append((
                        start_pos,
                        end_pos,
                        page.page_number,
                        block_idx,
                        block.bbox
                    ))
                    current_pos = start_pos
        
        return index_map
    
    def get_source_for_value(self, value: str) -> Optional[Tuple[int, BoundingBox]]:
        """Find source OCR block for an extracted value.
        
        Args:
            value: Extracted text value
            
        Returns:
            Tuple of (page_number, bounding_box) or None
        """
        if not value:
            return None
        
        # Try to find the value in the OCR text
        value_clean = value.strip().lower()
        full_text_lower = self.full_text.lower()
        
        # Find position in full text
        pos = full_text_lower.find(value_clean)
        if pos < 0:
            # Try word-by-word matching
            words = value_clean.split()
            if words:
                pos = full_text_lower.find(words[0])
        
        # Find which block contains this position
        if pos >= 0:
            for start, end, page_num, block_idx, bbox in self.text_index_map:
                if start <= pos < end:
                    return (page_num, bbox)
        
        # Fallback: return first block if we can't find exact match
        if self.ocr_output.pages and self.ocr_output.pages[0].blocks:
            return (1, self.ocr_output.pages[0].blocks[0].bbox)
        
        return None
    
    def get_all_blocks(self) -> List[Tuple[int, int, str, BoundingBox]]:
        """Get all text blocks with their positions.
        
        Returns list of (page_number, block_index, text, bbox)
        """
        blocks: List[Tuple[int, int, str, BoundingBox]] = []
        for page in self.ocr_output.pages:
            for idx, block in enumerate(page.blocks):
                blocks.append((page.page_number, idx, block.text, block.bbox))
        return blocks


class ExtractionService:
    """Service for extracting structured data from OCR output using LangExtract."""
    
    def __init__(
        self,
        firestore_client: Optional[FirestoreClient] = None,
    ):
        """Initialize extraction service.
        
        Args:
            firestore_client: Firestore client for persistence
        """
        self.firestore = firestore_client or get_firestore_client()
        self.schema = ExtractionSchema()
        logger.info("extraction_service_initialized")
    
    async def extract_from_ocr(
        self,
        document_id: str,
        ocr_output: OCROutput,
    ) -> Extraction:
        """Extract structured fields from OCR output.
        
        Args:
            document_id: Document ID
            ocr_output: OCR output with text and bounding boxes
            
        Returns:
            Extraction record with all extracted fields
        """
        logger.info("starting_extraction", document_id=document_id)
        
        # Create source mapper for coordinate mapping
        source_mapper = SourceMapping(ocr_output)
        
        # Get full text for extraction
        full_text = source_mapper.full_text
        
        # Create extraction record
        extraction = Extraction(
            document_id=document_id,
            status=ExtractionStatus.IN_PROGRESS,
        )
        extraction = self.firestore.create_extraction(extraction)
        logger.info("extraction_record_created", extraction_id=extraction.id)
        
        try:
            # Extract fields using LangExtract
            extracted_data = self._extract_fields(full_text)
            
            # Create extraction fields with source mapping
            fields = self._create_extraction_fields(
                extraction_id=extraction.id or "",
                extracted_data=extracted_data,
                source_mapper=source_mapper,
            )
            
            # Save fields to Firestore
            if fields:
                self.firestore.create_extraction_fields_batch(fields)
                logger.info("extraction_fields_saved", count=len(fields))
            
            # Calculate confidence scores
            confidence_scores = self._calculate_confidence_scores(fields)
            overall_confidence = self._calculate_overall_confidence(fields)
            
            # Update extraction record
            extraction.status = ExtractionStatus.COMPLETED
            extraction.extracted_at = datetime.now(timezone.utc)
            extraction.confidence_scores = confidence_scores
            extraction.overall_confidence = overall_confidence
            extraction = self.firestore.update_extraction(extraction)
            
            # Update document status
            self.firestore.update_document_status(
                document_id,
                DocumentStatus.EXTRACTED.value,
            )
            
            logger.info(
                "extraction_complete",
                document_id=document_id,
                extraction_id=extraction.id,
                field_count=len(fields),
                confidence=overall_confidence,
            )
            
            return extraction
            
        except Exception as e:
            logger.error("extraction_failed", document_id=document_id, error=str(e))
            extraction.status = ExtractionStatus.FAILED
            extraction.error_message = str(e)
            extraction = self.firestore.update_extraction(extraction)
            raise
    
    def _extract_fields(self, text: str) -> Dict[str, Any]:
        """Extract fields from text using LangExtract.
        
        Args:
            text: OCR text to extract from
            
        Returns:
            Dictionary of extracted field values
        """
        schema_dict = self.schema.get_schema_dict()
        
        logger.info("extracting_fields_with_langextract", field_count=len(schema_dict))
        
        try:
            result = extract(
                text=text,
                schema=schema_dict,
                instruction="""
                Extract all fields from this real estate sales contract.
                Return empty string or null for fields not found in the contract.
                For monetary values, return just the number without currency symbols.
                For dates, use YYYY-MM-DD format when possible.
                For arrays (inclusions/exclusions), return comma-separated values.
                """,
            )
            
            # Ensure we have a dictionary
            if isinstance(result, dict):
                return result
            elif isinstance(result, list) and result:
                return result[0] if isinstance(result[0], dict) else {}
            else:
                return {}
                
        except Exception as e:
            logger.error("langextract_failed", error=str(e))
            return {}
    
    def _create_extraction_fields(
        self,
        extraction_id: str,
        extracted_data: Dict[str, Any],
        source_mapper: SourceMapping,
    ) -> List[ExtractionField]:
        """Create ExtractionField records from extracted data.
        
        Args:
            extraction_id: Parent extraction ID
            extracted_data: Dictionary of extracted values
            source_mapper: Source mapper for coordinate lookup
            
        Returns:
            List of ExtractionField records
        """
        fields: List[ExtractionField] = []
        
        for field_def in self.schema.get_all_fields():
            value = extracted_data.get(field_def.name)
            
            # Skip empty values
            if value is None or value == "":
                continue
            
            # Convert value to string
            if isinstance(value, list):
                value_str = ", ".join(str(v) for v in value)
            else:
                value_str = str(value)
            
            # Map to source coordinates
            source_info = source_mapper.get_source_for_value(value_str)
            source_page = source_info[0] if source_info else None
            source_bbox = source_info[1] if source_info else None
            
            # Calculate confidence based on value presence and source mapping
            confidence = self._calculate_field_confidence(
                value_str, source_info is not None
            )
            
            field = ExtractionField(
                extraction_id=extraction_id,
                field_name=field_def.name,
                field_value=value_str,
                confidence=confidence,
                source_page=source_page,
                source_bbox=source_bbox,
            )
            fields.append(field)
        
        return fields
    
    def _calculate_field_confidence(
        self,
        value: str,
        has_source_mapping: bool,
    ) -> float:
        """Calculate confidence score for an extracted field.
        
        Args:
            value: Extracted value
            has_source_mapping: Whether source coordinates were found
            
        Returns:
            Confidence score between 0 and 1
        """
        base_confidence = 0.7
        
        # Boost confidence if we found source coordinates
        if has_source_mapping:
            base_confidence += 0.2
        
        # Reduce confidence for very short values (might be incomplete)
        if len(value) < 3:
            base_confidence -= 0.1
        
        # Cap between 0 and 1
        return max(0.0, min(1.0, base_confidence))
    
    def _calculate_confidence_scores(
        self,
        fields: List[ExtractionField],
    ) -> Dict[str, float]:
        """Calculate confidence scores by category.
        
        Args:
            fields: List of extraction fields
            
        Returns:
            Dictionary of category -> average confidence
        """
        categories = {
            "parties": ["buyer_name", "seller_name", "listing_agent_name", 
                       "buyer_agent_name", "title_company", "lender_name"],
            "property": ["property_address", "property_city", "property_state",
                        "property_zip", "parcel_number", "legal_description"],
            "financial": ["purchase_price", "earnest_money", "down_payment",
                         "financing_amount", "closing_costs"],
            "dates": ["contract_date", "closing_date", "possession_date",
                     "inspection_deadline", "financing_deadline"],
            "contingencies": ["inspection_contingency_days", "financing_contingency_days",
                            "appraisal_contingency_days", "sale_of_home_contingency"],
        }
        
        scores: Dict[str, float] = {}
        
        for category, field_names in categories.items():
            category_fields = [f for f in fields if f.field_name in field_names]
            if category_fields:
                scores[category] = sum(f.confidence for f in category_fields) / len(category_fields)
            else:
                scores[category] = 0.0
        
        return scores
    
    def _calculate_overall_confidence(self, fields: List[ExtractionField]) -> float:
        """Calculate overall extraction confidence.
        
        Args:
            fields: List of extraction fields
            
        Returns:
            Overall confidence score
        """
        if not fields:
            return 0.0
        
        total_confidence = sum(f.confidence for f in fields)
        return total_confidence / len(fields)
    
    def get_extraction_with_fields(
        self,
        document_id: str,
    ) -> Optional[Tuple[Extraction, List[ExtractionField]]]:
        """Get extraction and all its fields for a document.
        
        Args:
            document_id: Document ID
            
        Returns:
            Tuple of (Extraction, list of ExtractionFields) or None
        """
        extraction = self.firestore.get_extraction_by_document(document_id)
        if not extraction or not extraction.id:
            return None
        
        fields = self.firestore.list_extraction_fields(extraction.id)
        return (extraction, fields)
