from langextract import extract  # type: ignore[import-not-found]
from typing import List, Optional
import structlog
from datetime import datetime
import re

from ..models.contract import (
    Contract, Party, Property, PriceTerms, 
    Dates, Contingency, ContractStatus
)

logger = structlog.get_logger()

class ContractExtractor:
    """
    Extract structured contract data from OCR text using LangExtract.
    """
    
    # Field extraction schemas for LangExtract
    PARTY_SCHEMA = {
        "name": "Full name of the party",
        "role": "Role: buyer, seller, listing_agent, buyer_agent, title_company, lender",
        "address": "Street address if present",
        "phone": "Phone number if present",
        "email": "Email address if present"
    }
    
    PROPERTY_SCHEMA = {
        "address": "Full property street address",
        "city": "City name",
        "state": "State abbreviation",
        "zip_code": "ZIP code",
        "parcel_number": "Tax parcel/APN number",
        "legal_description": "Legal property description"
    }
    
    PRICE_SCHEMA = {
        "purchase_price": "Total purchase price as number",
        "earnest_money": "Earnest money deposit amount",
        "down_payment": "Down payment amount or percentage",
        "financing_amount": "Loan amount if applicable",
        "closing_costs": "Closing costs amount"
    }
    
    DATE_SCHEMA = {
        "contract_date": "Date contract was signed",
        "closing_date": "Scheduled closing date",
        "possession_date": "Possession/date of occupancy",
        "inspection_deadline": "Inspection contingency deadline",
        "financing_deadline": "Financing contingency deadline"
    }
    
    CONTINGENCY_SCHEMA = {
        "type": "Type: inspection, financing, appraisal, sale_of_home, other",
        "deadline": "Deadline date for contingency",
        "description": "Description of contingency terms",
        "satisfied": "Whether contingency has been satisfied"
    }
    
    def __init__(self) -> None:
        self.confidence_scores: List[float] = []
    
    async def extract(self, text: str) -> Contract:
        """
        Extract structured contract data from OCR text.
        """
        logger.info("starting_extraction", text_length=len(text))
        
        contract = Contract(
            status=ContractStatus.EXTRACTED,
            extraction_timestamp=datetime.utcnow()
        )
        
        # Extract parties
        contract.parties = await self._extract_parties(text)
        
        # Extract property details
        contract.property = await self._extract_property(text)
        
        # Extract price terms
        contract.price_terms = await self._extract_price_terms(text)
        
        # Extract dates
        contract.dates = await self._extract_dates(text)
        
        # Extract contingencies
        contract.contingencies = await self._extract_contingencies(text)
        
        # Extract additional fields
        contract.property_type = self._extract_property_type(text)
        contract.financing_type = self._extract_financing_type(text)
        contract.included_items = self._extract_included_items(text)
        contract.excluded_items = self._extract_excluded_items(text)
        contract.special_provisions = self._extract_special_provisions(text)
        
        # Calculate overall confidence
        contract.confidence = sum(self.confidence_scores) / max(len(self.confidence_scores), 1)
        
        logger.info("extraction_complete", confidence=contract.confidence)
        
        return contract
    
    async def _extract_parties(self, text: str) -> List[Party]:
        """Extract all parties from the contract."""
        try:
            parties_data = extract(
                text=text,
                schema=self.PARTY_SCHEMA,
                instruction="Extract all parties to this real estate contract (buyers, sellers, agents)",
                multiple=True
            )
            
            parties = []
            for pdata in parties_data:
                if pdata.get('name'):
                    parties.append(Party(**pdata))
            
            self.confidence_scores.append(0.8 if parties else 0.3)
            return parties
            
        except Exception as e:
            logger.error("party_extraction_failed", error=str(e))
            self.confidence_scores.append(0.1)
            return []
    
    async def _extract_property(self, text: str) -> Optional[Property]:
        """Extract property details."""
        try:
            prop_data = extract(
                text=text,
                schema=self.PROPERTY_SCHEMA,
                instruction="Extract the property address and legal details from this real estate contract"
            )
            
            if prop_data.get('address'):
                self.confidence_scores.append(0.9)
                return Property(**prop_data)
            
            self.confidence_scores.append(0.2)
            return None
            
        except Exception as e:
            logger.error("property_extraction_failed", error=str(e))
            self.confidence_scores.append(0.1)
            return None
    
    async def _extract_price_terms(self, text: str) -> Optional[PriceTerms]:
        """Extract price and financial terms."""
        try:
            price_data = extract(
                text=text,
                schema=self.PRICE_SCHEMA,
                instruction="Extract all financial terms: purchase price, earnest money, down payment, loan amount, closing costs"
            )
            
            # Convert string amounts to float
            for key in ['purchase_price', 'earnest_money', 'down_payment', 
                       'financing_amount', 'closing_costs']:
                if key in price_data and price_data[key]:
                    price_data[key] = self._parse_amount(price_data[key])
            
            self.confidence_scores.append(0.85 if price_data.get('purchase_price') else 0.4)
            return PriceTerms(**price_data)
            
        except Exception as e:
            logger.error("price_extraction_failed", error=str(e))
            self.confidence_scores.append(0.1)
            return None
    
    async def _extract_dates(self, text: str) -> Optional[Dates]:
        """Extract key dates from the contract."""
        try:
            dates_data = extract(
                text=text,
                schema=self.DATE_SCHEMA,
                instruction="Extract all important dates: contract date, closing date, possession date, inspection deadline, financing deadline"
            )
            
            # Parse date strings
            for key, value in dates_data.items():
                if value:
                    dates_data[key] = self._parse_date(value)
            
            has_closing = dates_data.get('closing_date') is not None
            self.confidence_scores.append(0.85 if has_closing else 0.5)
            
            return Dates(**dates_data)
            
        except Exception as e:
            logger.error("date_extraction_failed", error=str(e))
            self.confidence_scores.append(0.1)
            return None
    
    async def _extract_contingencies(self, text: str) -> List[Contingency]:
        """Extract contingencies."""
        try:
            cont_data = extract(
                text=text,
                schema=self.CONTINGENCY_SCHEMA,
                instruction="Extract all contingencies: inspection, financing, appraisal, sale of home, etc.",
                multiple=True
            )
            
            contingencies = []
            for cdata in cont_data:
                if cdata.get('type'):
                    if cdata.get('deadline'):
                        cdata['deadline'] = self._parse_date(cdata['deadline'])
                    contingencies.append(Contingency(**cdata))
            
            self.confidence_scores.append(0.75 if contingencies else 0.4)
            return contingencies
            
        except Exception as e:
            logger.error("contingency_extraction_failed", error=str(e))
            self.confidence_scores.append(0.1)
            return []
    
    def _extract_property_type(self, text: str) -> Optional[str]:
        """Extract property type (single family, condo, etc.)"""
        patterns = [
            r'(?:property\s+type|type\s+of\s+property)[\s:]+(\w+)',
            r'(single\s+family|condo|townhouse|multi-family|land|commercial)',
        ]
        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                return match.group(1).strip()
        return None
    
    def _extract_financing_type(self, text: str) -> Optional[str]:
        """Extract financing type."""
        patterns = [
            r'(conventional|FHA|VA|USDA|cash|seller\s+financing)',
            r'financing[\s:]+(\w+)',
        ]
        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                return match.group(1).strip()
        return None
    
    def _extract_included_items(self, text: str) -> List[str]:
        """Extract items included in sale."""
        # Look for sections about included items
        pattern = r'(?:included|inclusions|personal\s+property)[\s:]+(.+?)(?:\n|$)'
        matches = re.findall(pattern, text, re.IGNORECASE)
        items = []
        for match in matches:
            items.extend([i.strip() for i in match.split(',') if i.strip()])
        return items
    
    def _extract_excluded_items(self, text: str) -> List[str]:
        """Extract items excluded from sale."""
        pattern = r'(?:excluded|exclusions)[\s:]+(.+?)(?:\n|$)'
        matches = re.findall(pattern, text, re.IGNORECASE)
        items = []
        for match in matches:
            items.extend([i.strip() for i in match.split(',') if i.strip()])
        return items
    
    def _extract_special_provisions(self, text: str) -> Optional[str]:
        """Extract special provisions or additional terms."""
        pattern = r'(?:special\s+provisions?|additional\s+terms?)[\s:]+(.+?)(?:\n\n|$)'
        match = re.search(pattern, text, re.IGNORECASE | re.DOTALL)
        if match:
            return match.group(1).strip()
        return None
    
    def _parse_amount(self, amount_str: str) -> Optional[float]:
        """Parse monetary amount from string."""
        if not amount_str:
            return None
        # Remove currency symbols, commas, whitespace
        cleaned = re.sub(r'[^\d.]', '', str(amount_str))
        try:
            return float(cleaned) if cleaned else None
        except ValueError:
            return None
    
    def _parse_date(self, date_str: str) -> Optional[datetime]:
        """Parse date from various formats."""
        if not date_str:
            return None
        
        formats = [
            "%m/%d/%Y",
            "%m-%d-%Y",
            "%B %d, %Y",
            "%b %d, %Y",
            "%Y-%m-%d",
        ]
        
        for fmt in formats:
            try:
                return datetime.strptime(date_str.strip(), fmt)
            except ValueError:
                continue
        
        return None
