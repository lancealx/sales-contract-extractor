import React, { useEffect, useState } from 'react';
import { useParams, Link, useNavigate } from 'react-router-dom';
import { api } from '../lib/api';
import { DocumentDetailSkeleton } from '../components/Skeleton';
import {
  ArrowLeftIcon,
  ExclamationCircleIcon,
  CheckCircleIcon,
  ClockIcon,
  PlayIcon,
  PencilIcon,
  DocumentTextIcon,
} from '@heroicons/react/24/outline';

interface Document {
  document_id: string;
  filename: string;
  status: string;
  file_size: number;
  page_count?: number;
  upload_timestamp: string;
  content_type?: string;
  storage_path?: string;
  error_message?: string;
}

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
}

interface Extraction {
  extraction_id?: string;
  status: string;
  overall_confidence: number;
  confidence_scores: Record<string, number>;
  fields: ExtractionField[];
}

const statusConfig: Record<string, { icon: React.ReactNode; label: string; color: string }> = {
  pending: { icon: <ClockIcon className="h-5 w-5" />, label: 'Pending', color: 'text-yellow-600 bg-yellow-50' },
  processing_ocr: { icon: <ClockIcon className="h-5 w-5" />, label: 'Processing OCR', color: 'text-blue-600 bg-blue-50' },
  ocr_complete: { icon: <ClockIcon className="h-5 w-5" />, label: 'OCR Complete', color: 'text-blue-600 bg-blue-50' },
  extracting: { icon: <ClockIcon className="h-5 w-5" />, label: 'Extracting', color: 'text-blue-600 bg-blue-50' },
  completed: { icon: <CheckCircleIcon className="h-5 w-5" />, label: 'Completed', color: 'text-green-600 bg-green-50' },
  failed: { icon: <ExclamationCircleIcon className="h-5 w-5" />, label: 'Failed', color: 'text-red-600 bg-red-50' },
};

const formatFileSize = (bytes: number): string => {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
};

const formatDate = (timestamp: string): string => {
  const date = new Date(timestamp);
  return date.toLocaleString('en-US', {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
    hour: 'numeric',
    minute: '2-digit',
  });
};

const DocumentDetailPage: React.FC = () => {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const [document, setDocument] = useState<Document | null>(null);
  const [extraction, setExtraction] = useState<Extraction | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [processing, setProcessing] = useState(false);

  useEffect(() => {
    const fetchData = async () => {
      if (!id) return;
      
      setLoading(true);
      setError(null);
      
      try {
        const [docResponse, extractionResponse] = await Promise.all([
          api.documents.get(id),
          api.documents.getExtraction(id).catch(() => null),
        ]);
        
        setDocument(docResponse.data);
        if (extractionResponse) {
          setExtraction(extractionResponse.data);
        }
      } catch (err) {
        console.error('Failed to fetch document:', err);
        setError('Failed to load document. Please try again.');
      } finally {
        setLoading(false);
      }
    };

    fetchData();
  }, [id]);

  const handleProcess = async () => {
    if (!id) return;
    
    setProcessing(true);
    try {
      await api.documents.process(id);
      // Refresh document status
      const response = await api.documents.get(id);
      setDocument(response.data);
    } catch (err) {
      console.error('Failed to start processing:', err);
      setError('Failed to start processing. Please try again.');
    } finally {
      setProcessing(false);
    }
  };

  if (loading) {
    return <DocumentDetailSkeleton />;
  }

  if (error || !document) {
    return (
      <div className="text-center py-12">
        <ExclamationCircleIcon className="h-12 w-12 text-red-500 mx-auto mb-4" />
        <h3 className="text-lg font-medium text-gray-900 mb-2">
          {error || 'Document not found'}
        </h3>
        <Link to="/documents" className="text-blue-600 hover:text-blue-800">
          Back to documents
        </Link>
      </div>
    );
  }

  const status = statusConfig[document.status] || statusConfig.pending;

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:justify-between sm:items-start gap-4">
        <div>
          <Link
            to="/documents"
            className="inline-flex items-center gap-1 text-sm text-gray-500 hover:text-gray-700 mb-2"
          >
            <ArrowLeftIcon className="h-4 w-4" />
            Back to documents
          </Link>
          <h2 className="text-2xl font-bold text-gray-900 flex items-center gap-2">
            <DocumentTextIcon className="h-6 w-6 text-gray-400" />
            {document.filename}
          </h2>
          <p className="text-sm text-gray-500 mt-1">
            Uploaded on {formatDate(document.upload_timestamp)}
          </p>
        </div>
        
        <div className="flex gap-2">
          {document.status === 'pending' && (
            <button
              onClick={handleProcess}
              disabled={processing}
              className="flex items-center gap-2 px-4 py-2 bg-blue-600 text-white rounded-md hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed"
            >
              <PlayIcon className="h-5 w-5" />
              {processing ? 'Starting...' : 'Start Processing'}
            </button>
          )}
          {document.status === 'completed' && (
            <button
              onClick={() => navigate(`/documents/${id}/review`)}
              className="flex items-center gap-2 px-4 py-2 bg-green-600 text-white rounded-md hover:bg-green-700"
            >
              <PencilIcon className="h-5 w-5" />
              Review & Edit
            </button>
          )}
        </div>
      </div>

      {/* Status Banner */}
      <div className={`flex items-center gap-3 p-4 rounded-lg ${status.color}`}>
        {status.icon}
        <div>
          <p className="font-medium">{status.label}</p>
          {document.error_message && (
            <p className="text-sm mt-1">{document.error_message}</p>
          )}
        </div>
      </div>

      {/* Document Info Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="bg-white p-4 rounded-lg shadow">
          <p className="text-sm text-gray-500">File Size</p>
          <p className="text-lg font-medium text-gray-900">
            {formatFileSize(document.file_size)}
          </p>
        </div>
        <div className="bg-white p-4 rounded-lg shadow">
          <p className="text-sm text-gray-500">Pages</p>
          <p className="text-lg font-medium text-gray-900">
            {document.page_count || 'Unknown'}
          </p>
        </div>
        <div className="bg-white p-4 rounded-lg shadow">
          <p className="text-sm text-gray-500">Content Type</p>
          <p className="text-lg font-medium text-gray-900">
            {document.content_type || 'application/pdf'}
          </p>
        </div>
        <div className="bg-white p-4 rounded-lg shadow">
          <p className="text-sm text-gray-500">Document ID</p>
          <p className="text-sm font-medium text-gray-900 truncate">
            {document.document_id}
          </p>
        </div>
      </div>

      {/* Extraction Summary */}
      {extraction && extraction.status === 'completed' && (
        <div className="bg-white rounded-lg shadow p-6">
          <h3 className="text-lg font-semibold text-gray-900 mb-4">
            Extraction Summary
          </h3>
          
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-6">
            <div className="p-3 bg-gray-50 rounded">
              <p className="text-sm text-gray-500">Overall Confidence</p>
              <p className="text-xl font-semibold text-gray-900">
                {(extraction.overall_confidence * 100).toFixed(1)}%
              </p>
            </div>
            {Object.entries(extraction.confidence_scores).map(([category, score]) => (
              <div key={category} className="p-3 bg-gray-50 rounded">
                <p className="text-sm text-gray-500 capitalize">{category}</p>
                <p className="text-xl font-semibold text-gray-900">
                  {(score * 100).toFixed(1)}%
                </p>
              </div>
            ))}
          </div>

          <div className="flex justify-end">
            <button
              onClick={() => navigate(`/documents/${id}/review`)}
              className="flex items-center gap-2 px-4 py-2 bg-blue-600 text-white rounded-md hover:bg-blue-700"
            >
              <PencilIcon className="h-5 w-5" />
              Review Extraction
            </button>
          </div>
        </div>
      )}

      {/* Processing Notice */}
      {(document.status === 'processing_ocr' || document.status === 'extracting') && (
        <div className="bg-blue-50 border border-blue-200 rounded-lg p-6 text-center">
          <ClockIcon className="h-12 w-12 text-blue-500 mx-auto mb-4 animate-pulse" />
          <h3 className="text-lg font-medium text-blue-900 mb-2">Processing in progress</h3>
          <p className="text-blue-700">
            This document is being processed. The page will update automatically when complete.
          </p>
        </div>
      )}
    </div>
  );
};

export default DocumentDetailPage;
