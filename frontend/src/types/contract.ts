export interface Party {
  name?: string;
  role?: string;
  address?: string;
  phone?: string;
  email?: string;
}

export interface Property {
  address?: string;
  city?: string;
  state?: string;
  zip_code?: string;
  parcel_number?: string;
  legal_description?: string;
}

export interface PriceTerms {
  purchase_price?: number;
  earnest_money?: number;
  down_payment?: number;
  financing_amount?: number;
  closing_costs?: number;
}

export interface Dates {
  contract_date?: string;
  closing_date?: string;
  possession_date?: string;
  inspection_deadline?: string;
  financing_deadline?: string;
}

export interface Contingency {
  type?: string;
  deadline?: string;
  description?: string;
  satisfied?: boolean;
}

export interface Contract {
  id?: string;
  status: 'pending' | 'extracted' | 'verified' | 'error';
  parties: Party[];
  property?: Property;
  price_terms?: PriceTerms;
  dates?: Dates;
  contingencies: Contingency[];
  property_type?: string;
  financing_type?: string;
  included_items: string[];
  excluded_items: string[];
  special_provisions?: string;
  confidence: number;
  extraction_timestamp?: string;
  verified: boolean;
  verified_by?: string;
  verified_timestamp?: string;
}

export interface ExtractionResult {
  success: boolean;
  contract?: Contract;
  raw_text?: string;
  confidence: number;
  error_message?: string;
}

export interface FieldHighlight {
  field: string;
  value: string;
  confidence: number;
  sourceText?: string;
  page?: number;
  bbox?: { x: number; y: number; width: number; height: number };
}
