from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime
from enum import Enum

class ContractStatus(str, Enum):
    PENDING = "pending"
    EXTRACTED = "extracted"
    VERIFIED = "verified"
    ERROR = "error"

class Party(BaseModel):
    name: Optional[str] = None
    role: Optional[str] = None  # buyer, seller, agent, etc.
    address: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None

class Property(BaseModel):
    address: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    zip_code: Optional[str] = None
    parcel_number: Optional[str] = None
    legal_description: Optional[str] = None

class PriceTerms(BaseModel):
    purchase_price: Optional[float] = None
    earnest_money: Optional[float] = None
    down_payment: Optional[float] = None
    financing_amount: Optional[float] = None
    closing_costs: Optional[float] = None

class Dates(BaseModel):
    contract_date: Optional[datetime] = None
    closing_date: Optional[datetime] = None
    possession_date: Optional[datetime] = None
    inspection_deadline: Optional[datetime] = None
    financing_deadline: Optional[datetime] = None

class Contingency(BaseModel):
    type: Optional[str] = None  # inspection, financing, appraisal, sale of home
    deadline: Optional[datetime] = None
    description: Optional[str] = None
    satisfied: Optional[bool] = None

class Contract(BaseModel):
    id: Optional[str] = None
    status: ContractStatus = ContractStatus.PENDING
    
    # Parties (buyer, seller, agents)
    parties: List[Party] = []
    
    # Property details
    property: Optional[Property] = None
    
    # Price and terms
    price_terms: Optional[PriceTerms] = None
    
    # Key dates
    dates: Optional[Dates] = None
    
    # Contingencies
    contingencies: List[Contingency] = []
    
    # Additional fields
    property_type: Optional[str] = None
    financing_type: Optional[str] = None  # conventional, FHA, VA, cash
    included_items: List[str] = []  # appliances, fixtures, etc.
    excluded_items: List[str] = []
    special_provisions: Optional[str] = None
    
    # Extraction metadata
    confidence: float = 0.0
    extraction_timestamp: Optional[datetime] = None
    verified: bool = False
    verified_by: Optional[str] = None
    verified_timestamp: Optional[datetime] = None

class ExtractionResult(BaseModel):
    success: bool
    contract: Optional[Contract] = None
    raw_text: Optional[str] = None
    confidence: float = 0.0
    error_message: Optional[str] = None
