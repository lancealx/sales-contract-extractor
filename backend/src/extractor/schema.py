"""Extraction schema definitions for real estate contract fields."""
from typing import Dict, Any, List, Optional
from pydantic import BaseModel, Field


class FieldDefinition(BaseModel):
    """Definition of a field to extract."""
    
    name: str = Field(description="Field identifier")
    description: str = Field(description="Description for LangExtract")
    field_type: str = Field(default="string", description="Type: string, number, date, boolean, array")
    required: bool = Field(default=False, description="Whether field is required")
    example: Optional[str] = Field(default=None, description="Example value")


class ExtractionSchema:
    """Schema defining all fields to extract from real estate contracts.
    
    Defines 20+ fields covering parties, property, financial terms,
    dates, contingencies, and other contract details.
    """
    
    # Party fields (6 fields)
    BUYER_NAME = FieldDefinition(
        name="buyer_name",
        description="Full legal name of the buyer/purchaser",
        required=True,
        example="John A. Smith",
    )
    
    SELLER_NAME = FieldDefinition(
        name="seller_name",
        description="Full legal name of the seller",
        required=True,
        example="Jane B. Doe",
    )
    
    LISTING_AGENT_NAME = FieldDefinition(
        name="listing_agent_name",
        description="Name of the listing agent representing the seller",
        example="Alice Johnson, Realtor",
    )
    
    BUYER_AGENT_NAME = FieldDefinition(
        name="buyer_agent_name",
        description="Name of the buyer's agent",
        example="Bob Williams, Realtor",
    )
    
    TITLE_COMPANY = FieldDefinition(
        name="title_company",
        description="Name of the title company handling the closing",
        example="ABC Title Services LLC",
    )
    
    LENDER_NAME = FieldDefinition(
        name="lender_name",
        description="Name of the mortgage lender if financing",
        example="First National Bank",
    )
    
    # Property fields (6 fields)
    PROPERTY_ADDRESS = FieldDefinition(
        name="property_address",
        description="Full street address of the property including number and street",
        required=True,
        example="123 Main Street, Apt 4B",
    )
    
    PROPERTY_CITY = FieldDefinition(
        name="property_city",
        description="City where the property is located",
        required=True,
        example="Springfield",
    )
    
    PROPERTY_STATE = FieldDefinition(
        name="property_state",
        description="State abbreviation where the property is located",
        required=True,
        example="IL",
    )
    
    PROPERTY_ZIP = FieldDefinition(
        name="property_zip",
        description="ZIP code of the property location",
        required=True,
        example="62701",
    )
    
    PARCEL_NUMBER = FieldDefinition(
        name="parcel_number",
        description="Tax parcel number or APN (Assessor's Parcel Number)",
        example="12-34-56-789-000",
    )
    
    LEGAL_DESCRIPTION = FieldDefinition(
        name="legal_description",
        description="Full legal description of the property from the deed",
        example="Lot 5, Block 2, Oakwood Subdivision, according to plat recorded...",
    )
    
    # Financial fields (5 fields)
    PURCHASE_PRICE = FieldDefinition(
        name="purchase_price",
        description="Total purchase price of the property in dollars",
        required=True,
        field_type="number",
        example="350000.00",
    )
    
    EARNEST_MONEY = FieldDefinition(
        name="earnest_money",
        description="Earnest money deposit amount in dollars",
        field_type="number",
        example="5000.00",
    )
    
    DOWN_PAYMENT = FieldDefinition(
        name="down_payment",
        description="Down payment amount or percentage",
        example="70000.00 or 20%",
    )
    
    FINANCING_AMOUNT = FieldDefinition(
        name="financing_amount",
        description="Loan amount being financed in dollars",
        field_type="number",
        example="280000.00",
    )
    
    CLOSING_COSTS = FieldDefinition(
        name="closing_costs",
        description="Estimated closing costs amount or who pays (buyer/seller/split)",
        example="Buyer pays up to $5000",
    )
    
    # Date fields (5 fields)
    CONTRACT_DATE = FieldDefinition(
        name="contract_date",
        description="Date the contract was signed by all parties",
        required=True,
        field_type="date",
        example="2026-01-15",
    )
    
    CLOSING_DATE = FieldDefinition(
        name="closing_date",
        description="Scheduled closing date when ownership transfers",
        required=True,
        field_type="date",
        example="2026-03-15",
    )
    
    POSSESSION_DATE = FieldDefinition(
        name="possession_date",
        description="Date buyer takes possession of the property",
        field_type="date",
        example="2026-03-15 at closing",
    )
    
    INSPECTION_DEADLINE = FieldDefinition(
        name="inspection_deadline",
        description="Deadline for completing property inspection",
        field_type="date",
        example="2026-01-22",
    )
    
    FINANCING_DEADLINE = FieldDefinition(
        name="financing_deadline",
        description="Deadline for buyer to secure financing",
        field_type="date",
        example="2026-02-15",
    )
    
    # Contingency fields (4 fields)
    INSPECTION_CONTINGENCY_DAYS = FieldDefinition(
        name="inspection_contingency_days",
        description="Number of days for inspection contingency period",
        field_type="number",
        example="7",
    )
    
    FINANCING_CONTINGENCY_DAYS = FieldDefinition(
        name="financing_contingency_days",
        description="Number of days for financing contingency period",
        field_type="number",
        example="21",
    )
    
    APPRAISAL_CONTINGENCY_DAYS = FieldDefinition(
        name="appraisal_contingency_days",
        description="Number of days for appraisal contingency period",
        field_type="number",
        example="14",
    )
    
    SALE_OF_HOME_CONTINGENCY = FieldDefinition(
        name="sale_of_home_contingency",
        description="Details of sale of home contingency if present",
        example="Buyer must sell 456 Oak Ave by March 1, 2026",
    )
    
    # Additional fields (4 fields)
    PROPERTY_TYPE = FieldDefinition(
        name="property_type",
        description="Type of property: single_family, condo, townhouse, multi_family, land, commercial",
        example="single_family",
    )
    
    FINANCING_TYPE = FieldDefinition(
        name="financing_type",
        description="Type of financing: conventional, FHA, VA, USDA, cash, seller_financing",
        example="conventional",
    )
    
    INCLUSIONS = FieldDefinition(
        name="inclusions",
        description="Items included in the sale (appliances, fixtures, etc.)",
        field_type="array",
        example="Refrigerator, washer, dryer, window treatments",
    )
    
    EXCLUSIONS = FieldDefinition(
        name="exclusions",
        description="Items explicitly excluded from the sale",
        field_type="array",
        example="Chandelier in dining room, garden shed",
    )
    
    # Total: 30 fields
    
    @classmethod
    def get_all_fields(cls) -> List[FieldDefinition]:
        """Get all field definitions."""
        return [
            # Parties
            cls.BUYER_NAME,
            cls.SELLER_NAME,
            cls.LISTING_AGENT_NAME,
            cls.BUYER_AGENT_NAME,
            cls.TITLE_COMPANY,
            cls.LENDER_NAME,
            # Property
            cls.PROPERTY_ADDRESS,
            cls.PROPERTY_CITY,
            cls.PROPERTY_STATE,
            cls.PROPERTY_ZIP,
            cls.PARCEL_NUMBER,
            cls.LEGAL_DESCRIPTION,
            # Financial
            cls.PURCHASE_PRICE,
            cls.EARNEST_MONEY,
            cls.DOWN_PAYMENT,
            cls.FINANCING_AMOUNT,
            cls.CLOSING_COSTS,
            # Dates
            cls.CONTRACT_DATE,
            cls.CLOSING_DATE,
            cls.POSSESSION_DATE,
            cls.INSPECTION_DEADLINE,
            cls.FINANCING_DEADLINE,
            # Contingencies
            cls.INSPECTION_CONTINGENCY_DAYS,
            cls.FINANCING_CONTINGENCY_DAYS,
            cls.APPRAISAL_CONTINGENCY_DAYS,
            cls.SALE_OF_HOME_CONTINGENCY,
            # Additional
            cls.PROPERTY_TYPE,
            cls.FINANCING_TYPE,
            cls.INCLUSIONS,
            cls.EXCLUSIONS,
        ]
    
    @classmethod
    def get_schema_dict(cls) -> Dict[str, str]:
        """Get schema as dictionary for LangExtract."""
        return {
            field.name: field.description
            for field in cls.get_all_fields()
        }
    
    @classmethod
    def get_required_fields(cls) -> List[str]:
        """Get list of required field names."""
        return [
            field.name for field in cls.get_all_fields()
            if field.required
        ]
