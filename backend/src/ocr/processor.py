import pytesseract
from pdf2image import convert_from_bytes
from PIL import Image
import io
import cv2
import numpy as np
from typing import Optional
import structlog

logger = structlog.get_logger()

class OCRProcessor:
    def __init__(self, tesseract_cmd: str = "tesseract"):
        pytesseract.pytesseract.tesseract_cmd = tesseract_cmd
    
    async def process(self, file_contents: bytes, filename: str) -> str:
        """
        Process a file (PDF or image) and extract text using OCR.
        """
        if filename.lower().endswith('.pdf'):
            return await self._process_pdf(file_contents)
        else:
            return await self._process_image(file_contents)
    
    async def _process_pdf(self, pdf_bytes: bytes) -> str:
        """Convert PDF to images and OCR each page."""
        logger.info("processing_pdf", pages=0)
        
        images = convert_from_bytes(pdf_bytes, dpi=300)
        all_text = []
        
        for i, image in enumerate(images):
            logger.info("processing_page", page=i+1, total=len(images))
            text = self._ocr_image(image)
            all_text.append(f"--- Page {i+1} ---\n{text}")
        
        return "\n\n".join(all_text)
    
    async def _process_image(self, image_bytes: bytes) -> str:
        """Process a single image file."""
        image = Image.open(io.BytesIO(image_bytes))
        return self._ocr_image(image)
    
    def _ocr_image(self, image: Image.Image) -> str:
        """
        Perform OCR on an image with preprocessing for better accuracy.
        """
        # Convert PIL to OpenCV format
        img_array = np.array(image)
        
        # Preprocess image
        processed = self._preprocess(img_array)
        
        # Run OCR
        text = pytesseract.image_to_string(processed)
        
        return text.strip()
    
    def _preprocess(self, img: np.ndarray) -> np.ndarray:
        """
        Preprocess image for better OCR results.
        """
        # Convert to grayscale if needed
        if len(img.shape) == 3:
            gray = cv2.cvtColor(img, cv2.COLOR_RGB2GRAY)
        else:
            gray = img
        
        # Denoise
        denoised = cv2.fastNlMeansDenoising(gray)
        
        # Apply adaptive thresholding
        binary = cv2.adaptiveThreshold(
            denoised, 255, 
            cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
            cv2.THRESH_BINARY, 11, 2
        )
        
        return binary
