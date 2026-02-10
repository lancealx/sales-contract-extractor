import React, { useEffect, useState } from 'react';
import { useParams, Link, useNavigate } from 'react-router-dom';
import { api } from '../lib/api';
import { ReviewSkeleton } from '../components/Skeleton';
import {
  ArrowLeftIcon,
  ExclamationCircleIcon,
  CheckIcon,
  XMarkIcon,
  DocumentTextIcon,
  CodeBracketIcon,
  TableCellsIcon,
} from '@heroicons/react/24/outline';

interface ExtractionField {
  field_name: string;
  value: string;
  confidence: number;
  is_verified: boolean;
  source_page?: number;
  source_bbox?: {
    x: number;
    y: number;
    width: number;
    height: number;
  };
  original_value?: string;
  corrected_by?: string;
  corrected_at?: string;
}

interface Extraction {
  extraction_id: string;
  status: string;
  overall_confidence: number;
  confidence_scores: Record<string, number>;
  fields: ExtractionField[];
}

const fieldCategories: Record<string, string[]> = {
  parties: [
    'buyer_name',
    'seller_name',
    'listing_agent_name',
    'buyer_agent_name',
    'title_company',
    'lender_name',
  ],
  property: [
    'address',
    'city',
    'state',
    'zip',
    'parcel_number',
    'legal_description',
    'property_type',
  ],
  financial: [
    'purchase_price',
    'earnest_money',
    'down_payment',
    'financing_amount',
    'closing_costs',
    'financing_type',
  ],
  dates: [
    'contract_date',
    'closing_date',
    'possession_date',
    'inspection_deadline',
    'financing_deadline',
  ],
  contingencies: [
    'inspection_contingency_days',
    'financing_contingency_days',
    'appraisal_contingency_days',
    'sale_of_home_contingency_days',
  ],
  additional: [
    'inclusions',
    'exclusions',
  ],
};

const categoryLabels: Record<string, string> = {
  parties: 'Parties',
  property: 'Property Information',
  financial: 'Financial Terms',
  dates: 'Key Dates',
  contingencies: 'Contingencies',
  additional: 'Additional Terms',
};

const fieldLabels: Record<string, string> = {
  buyer_name: 'Buyer Name',
  seller_name: 'Seller Name',
  listing_agent_name: 'Listing Agent',
  buyer_agent_name: 'Buyer Agent',
  title_company: 'Title Company',
  lender_name: 'Lender',
  address: 'Property Address',
  city: 'City',
  state: 'State',
  zip: 'ZIP Code',
  parcel_number: 'Parcel Number',
  legal_description: 'Legal Description',
  property_type: 'Property Type',
  purchase_price: 'Purchase Price',
  earnest_money: 'Earnest Money',
  down_payment: 'Down Payment',
  financing_amount: 'Financing Amount',
  closing_costs: 'Closing Costs',
  financing_type: 'Financing Type',
  contract_date: 'Contract Date',
  closing_date: 'Closing Date',
  possession_date: 'Possession Date',
  inspection_deadline: 'Inspection Deadline',
  financing_deadline: 'Financing Deadline',
  inspection_contingency_days: 'Inspection (days)',
  financing_contingency_days: 'Financing (days)',
  appraisal_contingency_days: 'Appraisal (days)',
  sale_of_home_contingency_days: 'Sale of Home (days)',
  inclusions: 'Inclusions',
  exclusions: 'Exclusions',
};

const ReviewPage: React.FC = () => {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const [extraction, setExtraction] = useState<Extraction | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [editingField, setEditingField] = useState<string | null>(null);
  const [editValue, setEditValue] = useState('');
  const [saving, setSaving] = useState(false);
  const [exporting, setExporting] = useState<'json' | 'csv' | null>(null);

  useEffect(() => {
    const fetchExtraction = async () => {
      if (!id) return;
      
      setLoading(true);
      setError(null);
      
      try {
        const response = await api.documents.getExtraction(id);
        setExtraction(response.data);
      } catch (err) {
        console.error('Failed to fetch extraction:', err);
        setError('Failed to load extraction data. Please try again.');
      } finally {
        setLoading(false);
      }
    };

    fetchExtraction();
  }, [id]);

  const handleVerify = async (fieldName: string, isVerified: boolean) => {
    if (!extraction) return;
    
    setSaving(true);
    try {
      await api.extractions.updateField(extraction.extraction_id, fieldName, {
        is_verified: isVerified,
      });
      
      // Update local state
      setExtraction({
        ...extraction,
        fields: extraction.fields.map((f) =>
          f.field_name === fieldName ? { ...f, is_verified: isVerified } : f
        ),
      });
    } catch (err) {
      console.error('Failed to update field:', err);
      setError('Failed to update field. Please try again.');
    } finally {
      setSaving(false);
    }
  };

  const handleEdit = (field: ExtractionField) => {
    setEditingField(field.field_name);
    setEditValue(field.value);
  };

  const handleSaveEdit = async (fieldName: string) => {
    if (!extraction) return;
    
    setSaving(true);
    try {
      await api.extractions.updateField(extraction.extraction_id, fieldName, {
        value: editValue,
        is_verified: true,
      });
      
      // Update local state
      setExtraction({
        ...extraction,
        fields: extraction.fields.map((f) =>
          f.field_name === fieldName
            ? { ...f, value: editValue, is_verified: true }
            : f
        ),
      });
      
      setEditingField(null);
    } catch (err) {
      console.error('Failed to update field:', err);
      setError('Failed to save changes. Please try again.');
    } finally {
      setSaving(false);
    }
  };

  const getConfidenceColor = (confidence: number): string => {
    if (confidence >= 0.9) return 'bg-green-100 text-green-800';
    if (confidence >= 0.7) return 'bg-yellow-100 text-yellow-800';
    return 'bg-red-100 text-red-800';
  };

  const handleExportJson = async () => {
    if (!id) return;
    
    setExporting('json');
    try {
      const response = await api.documents.exportJson(id);
      const blob = new Blob([response.data], { type: 'application/json' });
      const url = window.URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      const filename = response.headers['content-disposition']?.split('filename=')[1]?.replace(/"/g, '') || `extraction_${id}.json`;
      link.setAttribute('download', filename);
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.URL.revokeObjectURL(url);
    } catch (err) {
      console.error('Failed to export JSON:', err);
      setError('Failed to export JSON. Please try again.');
    } finally {
      setExporting(null);
    }
  };

  const handleExportCsv = async () => {
    if (!id) return;
    
    setExporting('csv');
    try {
      const response = await api.documents.exportCsv(id);
      const blob = new Blob([response.data], { type: 'text/csv' });
      const url = window.URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      const filename = response.headers['content-disposition']?.split('filename=')[1]?.replace(/"/g, '') || `extraction_${id}.csv`;
      link.setAttribute('download', filename);
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.URL.revokeObjectURL(url);
    } catch (err) {
      console.error('Failed to export CSV:', err);
      setError('Failed to export CSV. Please try again.');
    } finally {
      setExporting(null);
    }
  };

  const getFieldByName = (name: string): ExtractionField | undefined => {
    return extraction?.fields.find((f) => f.field_name === name);
  };

  const verifiedCount = extraction?.fields.filter((f) => f.is_verified).length || 0;
  const totalFields = extraction?.fields.length || 0;

  if (loading) {
    return <ReviewSkeleton />;
  }

  if (error) {
    return (
      <div className="text-center py-12">
        <ExclamationCircleIcon className="h-12 w-12 text-red-500 mx-auto mb-4" />
        <h3 className="text-lg font-medium text-gray-900 mb-2">{error}</h3>
        <Link to={`/documents/${id}`} className="text-blue-600 hover:text-blue-800">
          Back to document
        </Link>
      </div>
    );
  }

  if (!extraction || extraction.status !== 'completed') {
    return (
      <div className="text-center py-12">
        <DocumentTextIcon className="h-12 w-12 text-gray-400 mx-auto mb-4" />
        <h3 className="text-lg font-medium text-gray-900 mb-2">
          Extraction not ready
        </h3>
        <p className="text-gray-600 mb-4">
          This document is still being processed. Please check back later.
        </p>
        <Link
          to={`/documents/${id}`}
          className="inline-flex items-center gap-2 px-4 py-2 bg-blue-600 text-white rounded-md hover:bg-blue-700"
        >
          <ArrowLeftIcon className="h-5 w-5" />
          Back to document
        </Link>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:justify-between sm:items-start gap-4">
        <div>
          <Link
            to={`/documents/${id}`}
            className="inline-flex items-center gap-1 text-sm text-gray-500 hover:text-gray-700 mb-2"
          >
            <ArrowLeftIcon className="h-4 w-4" />
            Back to document
          </Link>
          <h2 className="text-2xl font-bold text-gray-900">Review Extraction</h2>
          <p className="text-sm text-gray-500 mt-1">
            Verify and correct extracted fields
          </p>
        </div>
        
        <div className="flex items-center gap-4">
          <div className="text-sm text-gray-600">
            <span className="font-medium text-green-600">{verifiedCount}</span>
            {' / '}
            <span className="font-medium">{totalFields}</span> verified
          </div>
          <div className="flex gap-2">
            <button
              onClick={handleExportJson}
              disabled={exporting !== null}
              className="inline-flex items-center gap-2 px-3 py-2 bg-gray-100 text-gray-700 rounded-md hover:bg-gray-200 disabled:opacity-50 disabled:cursor-not-allowed"
              title="Export as JSON"
            >
              <CodeBracketIcon className="h-4 w-4" />
              {exporting === 'json' ? 'Exporting...' : 'JSON'}
            </button>
            <button
              onClick={handleExportCsv}
              disabled={exporting !== null}
              className="inline-flex items-center gap-2 px-3 py-2 bg-gray-100 text-gray-700 rounded-md hover:bg-gray-200 disabled:opacity-50 disabled:cursor-not-allowed"
              title="Export as CSV"
            >
              <TableCellsIcon className="h-4 w-4" />
              {exporting === 'csv' ? 'Exporting...' : 'CSV'}
            </button>
          </div>
          <button
            onClick={() => navigate(`/documents/${id}`)}
            className="px-4 py-2 bg-blue-600 text-white rounded-md hover:bg-blue-700"
          >
            Done
          </button>
        </div>
      </div>

      {/* Progress Bar */}
      <div className="bg-white rounded-lg shadow p-4">
        <div className="flex justify-between text-sm text-gray-600 mb-2">
          <span>Verification Progress</span>
          <span>{Math.round((verifiedCount / totalFields) * 100)}%</span>
        </div>
        <div className="w-full bg-gray-200 rounded-full h-2">
          <div
            className="bg-green-500 h-2 rounded-full transition-all"
            style={{ width: `${(verifiedCount / totalFields) * 100}%` }}
          />
        </div>
      </div>

      {/* Field Categories */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {Object.entries(fieldCategories).map(([category, fields]) => {
          const categoryFields = fields
            .map((name) => getFieldByName(name))
            .filter((f): f is ExtractionField => !!f);
          
          if (categoryFields.length === 0) return null;

          return (
            <div key={category} className="bg-white rounded-lg shadow p-6">
              <h3 className="text-lg font-semibold text-gray-900 mb-4">
                {categoryLabels[category]}
              </h3>
              
              <div className="space-y-3">
                {categoryFields.map((field) => (
                  <div
                    key={field.field_name}
                    className={`p-3 rounded-lg border ${
                      field.is_verified
                        ? 'border-green-200 bg-green-50'
                        : 'border-gray-200'
                    }`}
                  >
                    <div className="flex justify-between items-start gap-4">
                      <div className="flex-1 min-w-0">
                        <p className="text-sm text-gray-500 mb-1">
                          {fieldLabels[field.field_name] || field.field_name}
                        </p>
                        
                        {editingField === field.field_name ? (
                          <div className="flex gap-2">
                            <input
                              type="text"
                              value={editValue}
                              onChange={(e) => setEditValue(e.target.value)}
                              className="flex-1 px-2 py-1 border border-gray-300 rounded text-sm"
                              disabled={saving}
                            />
                            <button
                              onClick={() => handleSaveEdit(field.field_name)}
                              disabled={saving}
                              className="text-green-600 hover:text-green-800"
                            >
                              <CheckIcon className="h-5 w-5" />
                            </button>
                            <button
                              onClick={() => setEditingField(null)}
                              disabled={saving}
                              className="text-gray-400 hover:text-gray-600"
                            >
                              <XMarkIcon className="h-5 w-5" />
                            </button>
                          </div>
                        ) : (
                          <p className="text-gray-900 font-medium truncate">
                            {field.value || '-'}
                          </p>
                        )}
                      </div>
                      
                      {editingField !== field.field_name && (
                        <div className="flex items-center gap-2">
                          <span
                            className={`text-xs px-2 py-1 rounded-full ${getConfidenceColor(
                              field.confidence
                            )}`}
                          >
                            {(field.confidence * 100).toFixed(0)}%
                          </span>
                          
                          <button
                            onClick={() => handleEdit(field)}
                            className="text-gray-400 hover:text-gray-600 p-1"
                            title="Edit"
                          >
                            <DocumentTextIcon className="h-4 w-4" />
                          </button>
                          
                          <button
                            onClick={() => handleVerify(field.field_name, !field.is_verified)}
                            disabled={saving}
                            className={`p-1 rounded ${
                              field.is_verified
                                ? 'text-green-600 hover:text-green-800'
                                : 'text-gray-400 hover:text-gray-600'
                            }`}
                            title={field.is_verified ? 'Unverify' : 'Verify'}
                          >
                            <CheckIcon className="h-5 w-5" />
                          </button>
                        </div>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
};

export default ReviewPage;
