"""Models for the sales contract extractor."""
from src.models.contract import (
    Contract,
    ContractStatus,
    Party,
    Property,
    PriceTerms,
    Dates,
    Contingency,
    ExtractionResult,
)
from src.models.document import (
    Document,
    DocumentStatus,
    Extraction,
    ExtractionStatus,
    ExtractionField,
    BoundingBox,
    DocumentWithExtraction,
    OCRBlock,
    OCRPage,
    OCROutput,
)

__all__ = [
    # Contract models
    "Contract",
    "ContractStatus",
    "Party",
    "Property",
    "PriceTerms",
    "Dates",
    "Contingency",
    "ExtractionResult",
    # Document models
    "Document",
    "DocumentStatus",
    "Extraction",
    "ExtractionStatus",
    "ExtractionField",
    "BoundingBox",
    "DocumentWithExtraction",
    # OCR models
    "OCRBlock",
    "OCRPage",
    "OCROutput",
]
