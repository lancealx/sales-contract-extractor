from typing import Any
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import structlog
import os

from .config.settings import Settings
from .ocr.processor import OCRProcessor
from .extractor.contract_extractor import ContractExtractor
from .models.contract import Contract, ExtractionResult
from .api.documents import router as documents_router
from .api.extractions import router as extractions_router

logger = structlog.get_logger()
settings = Settings()

app = FastAPI(
    title="Sales Contract Extractor",
    description="Extract structured data from sales contracts using OCR and LangExtract",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include API routers
app.include_router(documents_router, prefix="/api")
app.include_router(extractions_router, prefix="/api")

ocr_processor = OCRProcessor()
contract_extractor = ContractExtractor()

@app.get("/health")
async def health_check() -> dict[str, Any]:
    return {"status": "healthy", "version": "1.0.0"}

@app.post("/api/extract", response_model=ExtractionResult)
async def extract_contract(file: UploadFile = File(...)) -> ExtractionResult:
    """
    Upload a sales contract (PDF or image) and extract structured data.
    """
    try:
        contents = await file.read()
        
        # Process OCR
        filename = file.filename or "unknown.pdf"
        text = await ocr_processor.process(contents, filename)
        
        # Extract structured data
        contract = await contract_extractor.extract(text)
        
        return ExtractionResult(
            success=True,
            contract=contract,
            raw_text=text,
            confidence=contract.confidence
        )
    except Exception as e:
        logger.error("extraction_failed", error=str(e))
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/contracts/{contract_id}")
async def get_contract(contract_id: str) -> dict[str, Any]:
    """Retrieve a previously extracted contract."""
    # TODO: Implement Firestore retrieval in future story
    raise HTTPException(status_code=501, detail="Not implemented yet")

@app.post("/api/contracts/{contract_id}/verify")
async def verify_extraction(contract_id: str, verified_data: dict) -> dict[str, Any]:
    """Submit verified/corrected extraction data."""
    # TODO: Implement verification workflow in future story
    raise HTTPException(status_code=501, detail="Not implemented yet")
