/**
 * Contract extraction types shared between frontend and backend
 */

/** Represents a monetary amount with currency */
export interface Money {
  amount: number;
  currency: string;
}

/** Represents a party in the contract (buyer, seller, agent, etc.) */
export interface Party {
  id: string;
  role: 'buyer' | 'seller' | 'buyer_agent' | 'seller_agent' | 'escrow' | 'lender' | 'other';
  name: string;
  email?: string;
  phone?: string;
  address?: string;
  licenseNumber?: string;
  brokerage?: string;
}

/** Represents a property address */
export interface PropertyAddress {
  street: string;
  city: string;
  state: string;
  zipCode: string;
  county?: string;
  country: string;
}

/** Represents property details */
export interface Property {
  address: PropertyAddress;
  legalDescription?: string;
  parcelNumber?: string;
  propertyType?: 'single_family' | 'condo' | 'townhouse' | 'multi_family' | 'land' | 'commercial' | 'other';
  yearBuilt?: number;
  squareFeet?: number;
  lotSize?: string;
  bedrooms?: number;
  bathrooms?: number;
}

/** Represents a date contingency or deadline */
export interface Contingency {
  type: 'inspection' | 'financing' | 'appraisal' | 'title' | 'sale_of_home' | 'other';
  deadline: string; // ISO date
  description?: string;
  satisfied?: boolean;
}

/** Represents contract financial terms */
export interface FinancialTerms {
  purchasePrice: Money;
  earnestMoney?: Money;
  downPayment?: Money;
  loanAmount?: Money;
  interestRate?: number;
  loanType?: string;
  closingCosts?: {
    buyerPays: Money;
    sellerPays: Money;
  };
  commission?: {
    totalPercent?: number;
    buyerAgentPercent?: number;
    sellerAgentPercent?: number;
  };
}

/** Main contract data structure */
export interface Contract {
  id: string;
  contractType: 'purchase_agreement' | 'listing_agreement' | 'lease' | 'other';
  status: 'draft' | 'active' | 'pending' | 'closed' | 'cancelled';
  
  // Dates
  contractDate?: string;
  effectiveDate?: string;
  closingDate?: string;
  expirationDate?: string;
  
  // Parties
  parties: Party[];
  
  // Property
  property: Property;
  
  // Financial
  financialTerms: FinancialTerms;
  
  // Items included/excluded
  includedItems?: string[];
  excludedItems?: string[];
  
  // Contingencies and deadlines
  contingencies: Contingency[];
  
  // Additional terms
  specialProvisions?: string;
  additionalTerms?: string;
  
  // Metadata
  confidence: number; // 0-1 extraction confidence
  extractedAt: string;
  verifiedAt?: string;
  verifiedBy?: string;
}

/** Result of contract extraction */
export interface ExtractionResult {
  success: boolean;
  contract?: Contract;
  rawText: string;
  confidence: number;
  errors?: string[];
  warnings?: string[];
}

/** API Response wrapper */
export interface ApiResponse<T> {
  success: boolean;
  data?: T;
  error?: string;
  message?: string;
}

/** Verification submission */
export interface VerificationSubmission {
  contractId: string;
  verifiedData: Partial<Contract>;
  corrections: Array<{
    field: string;
    originalValue: unknown;
    correctedValue: unknown;
  }>;
  verifiedBy: string;
  verifiedAt: string;
  notes?: string;
}

/** Pagination params */
export interface PaginationParams {
  page?: number;
  limit?: number;
  sortBy?: string;
  sortOrder?: 'asc' | 'desc';
}

/** Paginated response */
export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  limit: number;
  totalPages: number;
}
