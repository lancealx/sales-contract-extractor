import pytest
from httpx import AsyncClient
from fastapi.testclient import TestClient
from src.main import app

client = TestClient(app)

def test_health_check():
    """Test the health check endpoint."""
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"

def test_health_version():
    """Test that health check returns version."""
    response = client.get("/health")
    assert "version" in response.json()

# TODO: Add tests for:
# - PDF upload and OCR processing
# - Image upload and OCR processing  
# - Contract extraction with mocked LangExtract
# - Firestore integration
# - Error handling
