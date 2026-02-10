"""Firestore client for database operations."""
import os
import logging
from typing import Optional, List, Dict, Any
from datetime import datetime
from functools import lru_cache

from google.cloud import firestore  # type: ignore[import-untyped]
from google.oauth2 import service_account
from google.auth import credentials as auth_credentials

from src.models.document import Document, Extraction, ExtractionField

logger = logging.getLogger(__name__)


class FirestoreConfig:
    """Configuration for Firestore connection."""
    
    def __init__(
        self,
        project_id: Optional[str] = None,
        credentials_path: Optional[str] = None,
        emulator_host: Optional[str] = None,
    ):
        self.project_id = project_id or os.getenv("FIREBASE_PROJECT_ID") or os.getenv("GOOGLE_CLOUD_PROJECT", "")
        self.credentials_path = credentials_path or os.getenv("GOOGLE_APPLICATION_CREDENTIALS")
        self.emulator_host = emulator_host or os.getenv("FIRESTORE_EMULATOR_HOST")
    
    def is_emulator_mode(self) -> bool:
        """Check if running against Firestore emulator."""
        return bool(self.emulator_host)


class FirestoreClient:
    """Client for Firestore database operations."""
    
    COLLECTION_DOCUMENTS = "documents"
    COLLECTION_EXTRACTIONS = "extractions"
    COLLECTION_EXTRACTION_FIELDS = "extraction_fields"
    
    def __init__(self, config: Optional[FirestoreConfig] = None):
        """Initialize Firestore client."""
        self.config = config or FirestoreConfig()
        self._client: Optional[firestore.Client] = None
    
    def connect(self) -> "FirestoreClient":
        """Initialize connection to Firestore."""
        if self._client is not None:
            return self
        
        try:
            if self.config.is_emulator_mode():
                logger.info(f"Connecting to Firestore emulator at {self.config.emulator_host}")
                self._client = firestore.Client(
                    project=self.config.project_id or "demo-project",
                    credentials=auth_credentials.AnonymousCredentials(),
                )
            elif self.config.credentials_path and os.path.exists(self.config.credentials_path):
                logger.info(f"Connecting to Firestore with service account")
                credentials = service_account.Credentials.from_service_account_file(
                    self.config.credentials_path
                )
                self._client = firestore.Client(
                    project=self.config.project_id,
                    credentials=credentials,
                )
            else:
                logger.info("Connecting to Firestore with default credentials")
                self._client = firestore.Client(project=self.config.project_id)
            
            logger.info(f"Connected to Firestore project: {self._client.project}")
        except Exception as e:
            logger.error(f"Failed to connect to Firestore: {e}")
            raise
        
        return self
    
    @property
    def client(self) -> firestore.Client:
        """Get the Firestore client, initializing if necessary."""
        if self._client is None:
            self.connect()
        assert self._client is not None
        return self._client
    
    def close(self) -> None:
        """Close the Firestore connection."""
        if self._client:
            self._client.close()
            self._client = None
            logger.info("Firestore connection closed")
    
    def __enter__(self) -> "FirestoreClient":
        self.connect()
        return self
    
    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        self.close()
    
    # Document CRUD operations
    
    def create_document(self, doc: Document) -> Document:
        """Create a new document record."""
        if doc.id:
            doc_ref = self.client.collection(self.COLLECTION_DOCUMENTS).document(doc.id)
        else:
            doc_ref = self.client.collection(self.COLLECTION_DOCUMENTS).document()
        
        doc.id = doc_ref.id
        doc.created_at = datetime.utcnow()
        doc.updated_at = doc.created_at
        
        doc_ref.set(doc.to_firestore_dict())
        logger.debug(f"Created document {doc.id}")
        return doc
    
    def get_document(self, doc_id: str) -> Optional[Document]:
        """Get a document by ID."""
        doc_ref = self.client.collection(self.COLLECTION_DOCUMENTS).document(doc_id)
        snapshot = doc_ref.get()
        
        if not snapshot.exists:
            return None
        
        return Document.from_firestore_dict(snapshot.id, snapshot.to_dict())
    
    def update_document(self, doc: Document) -> Document:
        """Update an existing document."""
        if not doc.id:
            raise ValueError("Document must have an ID to update")
        
        doc.updated_at = datetime.utcnow()
        doc_ref = self.client.collection(self.COLLECTION_DOCUMENTS).document(doc.id)
        doc_ref.update(doc.to_firestore_dict())
        logger.debug(f"Updated document {doc.id}")
        return doc
    
    def update_document_fields(self, doc_id: str, updates: Dict[str, Any]) -> None:
        """Update specific fields of a document.
        
        Args:
            doc_id: Document ID
            updates: Dictionary of fields to update
        """
        if "updated_at" not in updates:
            updates["updated_at"] = datetime.utcnow()
        
        doc_ref = self.client.collection(self.COLLECTION_DOCUMENTS).document(doc_id)
        doc_ref.update(updates)
        logger.debug(f"Updated document {doc_id} fields: {list(updates.keys())}")
    
    def update_document_status(
        self, doc_id: str, status: str, error_message: Optional[str] = None
    ) -> None:
        """Update document status efficiently."""
        update_data: Dict[str, Any] = {
            "status": status,
            "updated_at": datetime.utcnow(),
        }
        if error_message:
            update_data["error_message"] = error_message
        
        doc_ref = self.client.collection(self.COLLECTION_DOCUMENTS).document(doc_id)
        doc_ref.update(update_data)
        logger.debug(f"Updated document {doc_id} status to {status}")
    
    def delete_document(self, doc_id: str) -> bool:
        """Delete a document and its associated extractions."""
        # Delete associated extraction fields first
        extraction_fields = self.list_extraction_fields_by_document(doc_id)
        for field in extraction_fields:
            if field.id:
                self.delete_extraction_field(field.id)
        
        # Delete associated extractions
        extractions = self.list_extractions_by_document(doc_id)
        for extraction in extractions:
            if extraction.id:
                self.delete_extraction(extraction.id)
        
        # Delete the document
        doc_ref = self.client.collection(self.COLLECTION_DOCUMENTS).document(doc_id)
        doc_ref.delete()
        logger.debug(f"Deleted document {doc_id}")
        return True
    
    def list_documents(
        self, status: Optional[str] = None, limit: int = 100, offset: int = 0
    ) -> List[Document]:
        """List documents, optionally filtered by status with pagination."""
        query = self.client.collection(self.COLLECTION_DOCUMENTS).order_by(
            "created_at", direction=firestore.Query.DESCENDING
        ).limit(limit)
        
        if status:
            query = query.where("status", "==", status)
        
        if offset > 0:
            query = query.offset(offset)
        
        docs = query.stream()
        return [Document.from_firestore_dict(d.id, d.to_dict()) for d in docs]
    
    def count_documents(self, status: Optional[str] = None) -> int:
        """Count total documents, optionally filtered by status."""
        query = self.client.collection(self.COLLECTION_DOCUMENTS)
        
        if status:
            query = query.where("status", "==", status)
        
        return len(list(query.stream()))
    
    # Extraction CRUD operations
    
    def create_extraction(self, extraction: Extraction) -> Extraction:
        """Create a new extraction record."""
        if extraction.id:
            doc_ref = self.client.collection(self.COLLECTION_EXTRACTIONS).document(extraction.id)
        else:
            doc_ref = self.client.collection(self.COLLECTION_EXTRACTIONS).document()
        
        extraction.id = doc_ref.id
        extraction.created_at = datetime.utcnow()
        extraction.updated_at = extraction.created_at
        
        doc_ref.set(extraction.to_firestore_dict())
        logger.debug(f"Created extraction {extraction.id}")
        return extraction
    
    def get_extraction(self, extraction_id: str) -> Optional[Extraction]:
        """Get an extraction by ID."""
        doc_ref = self.client.collection(self.COLLECTION_EXTRACTIONS).document(extraction_id)
        snapshot = doc_ref.get()
        
        if not snapshot.exists:
            return None
        
        return Extraction.from_firestore_dict(snapshot.id, snapshot.to_dict())
    
    def get_extraction_by_document(self, document_id: str) -> Optional[Extraction]:
        """Get the most recent extraction for a document."""
        query = (
            self.client.collection(self.COLLECTION_EXTRACTIONS)
            .where("document_id", "==", document_id)
            .order_by("created_at", direction=firestore.Query.DESCENDING)
            .limit(1)
        )
        
        docs = list(query.stream())
        if not docs:
            return None
        
        return Extraction.from_firestore_dict(docs[0].id, docs[0].to_dict())
    
    def update_extraction(self, extraction: Extraction) -> Extraction:
        """Update an existing extraction."""
        if not extraction.id:
            raise ValueError("Extraction must have an ID to update")
        
        extraction.updated_at = datetime.utcnow()
        doc_ref = self.client.collection(self.COLLECTION_EXTRACTIONS).document(extraction.id)
        doc_ref.update(extraction.to_firestore_dict())
        logger.debug(f"Updated extraction {extraction.id}")
        return extraction
    
    def delete_extraction(self, extraction_id: str) -> bool:
        """Delete an extraction and its associated fields."""
        # Delete associated fields first
        fields = self.list_extraction_fields(extraction_id)
        for field in fields:
            if field.id:
                self.delete_extraction_field(field.id)
        
        doc_ref = self.client.collection(self.COLLECTION_EXTRACTIONS).document(extraction_id)
        doc_ref.delete()
        logger.debug(f"Deleted extraction {extraction_id}")
        return True
    
    def list_extractions_by_document(self, document_id: str) -> List[Extraction]:
        """List all extractions for a document."""
        query = (
            self.client.collection(self.COLLECTION_EXTRACTIONS)
            .where("document_id", "==", document_id)
            .order_by("created_at", direction=firestore.Query.DESCENDING)
        )
        
        docs = query.stream()
        return [Extraction.from_firestore_dict(d.id, d.to_dict()) for d in docs]
    
    # ExtractionField CRUD operations
    
    def create_extraction_field(self, field: ExtractionField) -> ExtractionField:
        """Create a new extraction field record."""
        if field.id:
            doc_ref = self.client.collection(self.COLLECTION_EXTRACTION_FIELDS).document(field.id)
        else:
            doc_ref = self.client.collection(self.COLLECTION_EXTRACTION_FIELDS).document()
        
        field.id = doc_ref.id
        field.created_at = datetime.utcnow()
        
        doc_ref.set(field.to_firestore_dict())
        logger.debug(f"Created extraction field {field.id}")
        return field
    
    def create_extraction_fields_batch(
        self, fields: List[ExtractionField]
    ) -> List[ExtractionField]:
        """Create multiple extraction fields in a batch."""
        batch = self.client.batch()
        created_fields: List[ExtractionField] = []
        
        for field in fields:
            if field.id:
                doc_ref = self.client.collection(self.COLLECTION_EXTRACTION_FIELDS).document(field.id)
            else:
                doc_ref = self.client.collection(self.COLLECTION_EXTRACTION_FIELDS).document()
            
            field.id = doc_ref.id
            field.created_at = datetime.utcnow()
            batch.set(doc_ref, field.to_firestore_dict())
            created_fields.append(field)
        
        batch.commit()
        logger.debug(f"Created {len(created_fields)} extraction fields in batch")
        return created_fields
    
    def get_extraction_field(self, field_id: str) -> Optional[ExtractionField]:
        """Get an extraction field by ID."""
        doc_ref = self.client.collection(self.COLLECTION_EXTRACTION_FIELDS).document(field_id)
        snapshot = doc_ref.get()
        
        if not snapshot.exists:
            return None
        
        return ExtractionField.from_firestore_dict(snapshot.id, snapshot.to_dict())
    
    def update_extraction_field(self, field: ExtractionField) -> ExtractionField:
        """Update an existing extraction field."""
        if not field.id:
            raise ValueError("ExtractionField must have an ID to update")
        
        doc_ref = self.client.collection(self.COLLECTION_EXTRACTION_FIELDS).document(field.id)
        doc_ref.update(field.to_firestore_dict())
        logger.debug(f"Updated extraction field {field.id}")
        return field
    
    def verify_extraction_field(
        self,
        field_id: str,
        verified_value: str,
        verified_by: str,
    ) -> ExtractionField:
        """Mark an extraction field as verified with a corrected value."""
        doc_ref = self.client.collection(self.COLLECTION_EXTRACTION_FIELDS).document(field_id)
        
        updates = {
            "field_value": verified_value,
            "verified": True,
            "verified_by": verified_by,
            "verified_at": datetime.utcnow(),
            "updated_at": datetime.utcnow(),
        }
        
        doc_ref.update(updates)
        
        # Return updated field
        snapshot = doc_ref.get()
        return ExtractionField.from_firestore_dict(snapshot.id, snapshot.to_dict())

    def update_extraction_field_correction(
        self,
        field_id: str,
        new_value: str,
        corrected_by: str,
        notes: Optional[str] = None,
        is_verified: bool = True,
    ) -> ExtractionField:
        """Update an extraction field with a correction and audit trail.
        
        Args:
            field_id: The field ID
            new_value: The corrected value
            corrected_by: User who made the correction
            notes: Optional correction notes
            is_verified: Whether to mark the field as verified
            
        Returns:
            Updated ExtractionField
        """
        # Get current field to preserve original value
        current_field = self.get_extraction_field(field_id)
        if not current_field:
            raise ValueError(f"Field not found: {field_id}")
        
        doc_ref = self.client.collection(self.COLLECTION_EXTRACTION_FIELDS).document(field_id)
        
        # Track original value on first correction
        updates: Dict[str, Any] = {
            "field_value": new_value,
            "corrected_by": corrected_by,
            "corrected_at": datetime.utcnow(),
            "updated_at": datetime.utcnow(),
        }
        
        # Store original value if not already stored
        if current_field.original_value is None and current_field.field_value != new_value:
            updates["original_value"] = current_field.field_value
        
        if notes:
            updates["correction_notes"] = notes
        
        if is_verified:
            updates["verified"] = True
            updates["verified_by"] = corrected_by
            updates["verified_at"] = datetime.utcnow()
        
        doc_ref.update(updates)
        logger.debug(f"Updated field {field_id} correction by {corrected_by}")
        
        # Return updated field
        snapshot = doc_ref.get()
        return ExtractionField.from_firestore_dict(snapshot.id, snapshot.to_dict())

    def batch_update_extraction_fields(
        self,
        updates: List[Dict[str, Any]],
    ) -> List[ExtractionField]:
        """Update multiple extraction fields in a batch.
        
        Args:
            updates: List of update dicts with keys:
                - field_id: str (required)
                - new_value: str (required)
                - corrected_by: str (required)
                - notes: Optional[str]
                - is_verified: bool (default True)
                
        Returns:
            List of updated ExtractionField objects
        """
        updated_fields: List[ExtractionField] = []
        
        for update in updates:
            field_id = update["field_id"]
            new_value = update["new_value"]
            corrected_by = update["corrected_by"]
            notes = update.get("notes")
            is_verified = update.get("is_verified", True)
            
            updated_field = self.update_extraction_field_correction(
                field_id=field_id,
                new_value=new_value,
                corrected_by=corrected_by,
                notes=notes,
                is_verified=is_verified,
            )
            updated_fields.append(updated_field)
        
        logger.debug(f"Batch updated {len(updated_fields)} fields")
        return updated_fields
    
    def delete_extraction_field(self, field_id: str) -> bool:
        """Delete an extraction field."""
        doc_ref = self.client.collection(self.COLLECTION_EXTRACTION_FIELDS).document(field_id)
        doc_ref.delete()
        logger.debug(f"Deleted extraction field {field_id}")
        return True
    
    def list_extraction_fields(self, extraction_id: str) -> List[ExtractionField]:
        """List all extraction fields for an extraction."""
        query = (
            self.client.collection(self.COLLECTION_EXTRACTION_FIELDS)
            .where("extraction_id", "==", extraction_id)
            .order_by("field_name")
        )
        
        docs = query.stream()
        return [ExtractionField.from_firestore_dict(d.id, d.to_dict()) for d in docs]
    
    def list_extraction_fields_by_document(self, document_id: str) -> List[ExtractionField]:
        """List all extraction fields for a document (via its extraction)."""
        extraction = self.get_extraction_by_document(document_id)
        if not extraction or not extraction.id:
            return []
        
        return self.list_extraction_fields(extraction.id)
    
    def get_extraction_field_by_name(
        self, extraction_id: str, field_name: str
    ) -> Optional[ExtractionField]:
        """Get a specific extraction field by name."""
        query = (
            self.client.collection(self.COLLECTION_EXTRACTION_FIELDS)
            .where("extraction_id", "==", extraction_id)
            .where("field_name", "==", field_name)
            .limit(1)
        )
        
        docs = list(query.stream())
        if not docs:
            return None
        
        return ExtractionField.from_firestore_dict(docs[0].id, docs[0].to_dict())


@lru_cache()
def get_firestore_client() -> FirestoreClient:
    """Get a cached Firestore client instance."""
    return FirestoreClient().connect()
