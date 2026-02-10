"""OCR processor for extracting text with bounding boxes from PDFs and images."""
import pytesseract  # type: ignore[import-untyped]
from pdf2image import convert_from_bytes
from PIL import Image
from typing import List
import structlog

from src.models.document import OCRBlock, OCRPage, OCROutput, BoundingBox

logger = structlog.get_logger()


class OCRProcessor:
    """Process PDFs and images using Tesseract OCR with bounding box extraction."""
    
    def __init__(self, tesseract_cmd: str = "tesseract", dpi: int = 300):
        """Initialize OCR processor.
        
        Args:
            tesseract_cmd: Path to tesseract executable
            dpi: DPI for PDF to image conversion
        """
        pytesseract.pytesseract.tesseract_cmd = tesseract_cmd
        self.dpi = dpi
    
    async def process_pdf(self, pdf_bytes: bytes, document_id: str) -> OCROutput:
        """Process a PDF file and extract text with bounding boxes.
        
        Args:
            pdf_bytes: Raw PDF file contents
            document_id: Document ID for reference
            
        Returns:
            OCROutput with extracted text and bounding boxes per page
        """
        logger.info("ocr_processing_started", document_id=document_id)
        
        # Convert PDF to images
        images = convert_from_bytes(pdf_bytes, dpi=self.dpi)
        logger.info("pdf_converted_to_images", document_id=document_id, page_count=len(images))
        
        pages: List[OCRPage] = []
        
        for page_num, image in enumerate(images, start=1):
            logger.info("processing_page", document_id=document_id, page=page_num, total=len(images))
            page = self._process_page(image, page_num)
            pages.append(page)
        
        output = OCROutput(
            document_id=document_id,
            pages=pages,
            total_pages=len(pages),
        )
        
        logger.info("ocr_processing_complete", document_id=document_id, total_pages=len(pages))
        return output
    
    def _process_page(self, image: Image.Image, page_number: int) -> OCRPage:
        """Process a single page/image and extract text blocks with bounding boxes.
        
        Args:
            image: PIL Image
            page_number: Page number (1-indexed)
            
        Returns:
            OCRPage with extracted blocks
        """
        width, height = image.size
        
        # Use image_to_data to get text with bounding boxes
        data = pytesseract.image_to_data(image, output_type=pytesseract.Output.DICT)
        
        blocks: List[OCRBlock] = []
        
        # Process each text element
        for i in range(len(data["text"])):
            text = data["text"][i].strip()
            conf = int(data["conf"][i])
            
            # Skip empty text and low confidence items
            if not text or conf < 0:
                continue
            
            # Create bounding box
            bbox = BoundingBox(
                x=float(data["left"][i]),
                y=float(data["top"][i]),
                width=float(data["width"][i]),
                height=float(data["height"][i]),
            )
            
            block = OCRBlock(
                text=text,
                bbox=bbox,
                confidence=float(conf),
            )
            blocks.append(block)
        
        return OCRPage(
            page_number=page_number,
            width=width,
            height=height,
            blocks=blocks,
        )
    
    async def process(self, file_bytes: bytes, filename: str) -> str:
        """Process a file and return extracted text.
        
        This is a convenience method that processes the file and returns
        just the full text, suitable for the extraction pipeline.
        
        Args:
            file_bytes: Raw file contents
            filename: Original filename (used to determine file type)
            
        Returns:
            Extracted text from the document
        """
        # Generate a temporary document ID for this processing
        import uuid
        document_id = f"temp-{uuid.uuid4().hex[:8]}"
        
        # Process based on file extension
        if filename.lower().endswith('.pdf'):
            ocr_output = await self.process_pdf(file_bytes, document_id)
        else:
            # For images, wrap in a single page
            from PIL import Image
            import io
            image = Image.open(io.BytesIO(file_bytes))
            page = self._process_page(image, 1)
            ocr_output = OCROutput(
                document_id=document_id,
                pages=[page],
                total_pages=1,
            )
        
        return self.get_full_text(ocr_output)
    
    def get_full_text(self, ocr_output: OCROutput) -> str:
        """Get full text from OCR output as a single string.
        
        Args:
            ocr_output: OCR output to convert
            
        Returns:
            Full text content
        """
        lines: List[str] = []
        
        for page in ocr_output.pages:
            lines.append(f"--- Page {page.page_number} ---")
            # Group blocks by approximate line (using y-coordinate)
            sorted_blocks = sorted(page.blocks, key=lambda b: (b.bbox.y, b.bbox.x))
            
            current_line: List[str] = []
            current_y: float = -1
            line_threshold: float = 10.0  # Pixels difference to consider same line
            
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
