import os
import json
import tempfile
from pathlib import Path
from functools import lru_cache
from typing import List, Optional


class Settings:
    """Application settings with support for Cloud Run environment."""
    
    # API Configuration
    API_V1_STR: str = "/api/v1"
    PROJECT_NAME: str = "Sales Contract Extractor"
    VERSION: str = "1.0.0"
    
    # Environment
    APP_ENV: str = "development"
    DEBUG: bool = True
    LOG_LEVEL: str = "INFO"
    
    # CORS - supports comma-separated origins in Cloud Run
    BACKEND_CORS_ORIGINS: List[str] = ["http://localhost:3000", "http://localhost:5173"]
    
    # GCP Configuration
    GCP_PROJECT_ID: str = ""
    GCP_STORAGE_BUCKET: str = ""
    FIRESTORE_COLLECTION: str = "contracts"
    
    # Firebase/Firestore Configuration
    FIREBASE_PROJECT_ID: str = ""
    GOOGLE_APPLICATION_CREDENTIALS: str = ""
    FIRESTORE_EMULATOR_HOST: str = ""
    
    # OCR Configuration
    TESSERACT_CMD: str = "tesseract"
    OCR_DPI: int = 300
    
    # LangExtract/OpenAI Configuration
    OPENAI_API_KEY: str = ""
    LANGEXTRACT_API_KEY: str = ""
    
    # Cloud Run specific
    PORT: int = 8000
    
    # Service account key from Secret Manager (mounted as file in Cloud Run)
    GOOGLE_APPLICATION_CREDENTIALS_SECRET: Optional[str] = None

    def __init__(self):
        """Initialize settings from environment variables."""
        # Load from environment variables
        self.APP_ENV = os.getenv("APP_ENV", "development")
        self.DEBUG = os.getenv("APP_ENV", "development") == "development"
        self.LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
        
        # Parse CORS origins
        cors_origins = os.getenv("BACKEND_CORS_ORIGINS", "http://localhost:3000,http://localhost:5173")
        self.BACKEND_CORS_ORIGINS = [origin.strip() for origin in cors_origins.split(",") if origin.strip()]
        
        # GCP settings
        self.GCP_PROJECT_ID = os.getenv("GCP_PROJECT_ID", "")
        self.GCP_STORAGE_BUCKET = os.getenv("GCP_STORAGE_BUCKET", "")
        self.FIRESTORE_COLLECTION = os.getenv("FIRESTORE_COLLECTION", "contracts")
        
        # Firebase settings
        self.FIREBASE_PROJECT_ID = os.getenv("FIREBASE_PROJECT_ID", "")
        self.GOOGLE_APPLICATION_CREDENTIALS = os.getenv("GOOGLE_APPLICATION_CREDENTIALS", "")
        self.FIRESTORE_EMULATOR_HOST = os.getenv("FIRESTORE_EMULATOR_HOST", "")
        
        # OCR settings
        self.TESSERACT_CMD = os.getenv("TESSERACT_CMD", "tesseract")
        self.OCR_DPI = int(os.getenv("OCR_DPI", "300"))
        
        # API keys
        self.OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
        self.LANGEXTRACT_API_KEY = os.getenv("LANGEXTRACT_API_KEY", self.OPENAI_API_KEY)
        
        # Cloud Run port
        self.PORT = int(os.getenv("PORT", "8000"))
        
        # Load secrets from mounted files
        self._load_secrets_from_files()
        
    def _load_secrets_from_files(self) -> None:
        """Load secrets from files mounted by Secret Manager."""
        # Secret Manager mounts secrets as files in /secrets/
        secrets_dir = "/secrets"
        
        # Try to load OPENAI_API_KEY from secret file
        if not self.OPENAI_API_KEY:
            secret_path = os.path.join(secrets_dir, "openai-api-key")
            if os.path.exists(secret_path):
                with open(secret_path, 'r') as f:
                    self.OPENAI_API_KEY = f.read().strip()
                    self.LANGEXTRACT_API_KEY = self.OPENAI_API_KEY
        
        # Try to load service account key from secret file
        sa_secret_path = os.path.join(secrets_dir, "sa-key")
        if os.path.exists(sa_secret_path) and not self.GOOGLE_APPLICATION_CREDENTIALS:
            with open(sa_secret_path, 'r') as f:
                sa_key = f.read()
            
            # Write to temp file
            fd, temp_path = tempfile.mkstemp(suffix='.json')
            with os.fdopen(fd, 'w') as f:
                f.write(sa_key)
            self.GOOGLE_APPLICATION_CREDENTIALS = temp_path
            self.GOOGLE_APPLICATION_CREDENTIALS_SECRET = temp_path


@lru_cache()
def get_settings() -> Settings:
    return Settings()


def is_cloud_run() -> bool:
    """Check if running in Cloud Run environment."""
    return os.getenv("K_SERVICE") is not None


def get_cloud_run_service_url() -> Optional[str]:
    """Get the Cloud Run service URL if running in Cloud Run."""
    return os.getenv("K_SERVICE")
