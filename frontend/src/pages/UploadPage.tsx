import React, { useCallback, useState } from 'react';
import { useDropzone, FileRejection } from 'react-dropzone';
import { useNavigate } from 'react-router-dom';
import { api } from '../lib/api';
import { ArrowUpTrayIcon, DocumentIcon, XCircleIcon, ArrowPathIcon } from '@heroicons/react/24/outline';

const MAX_FILE_SIZE = 50 * 1024 * 1024; // 50MB in bytes

interface UploadError {
  message: string;
  type: 'validation' | 'upload' | 'network';
}

const UploadPage: React.FC = () => {
  const navigate = useNavigate();
  const [uploading, setUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [error, setError] = useState<UploadError | null>(null);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);

  const validateFile = (file: File): UploadError | null => {
    if (file.type !== 'application/pdf') {
      return {
        message: 'Invalid file type. Please upload a PDF file.',
        type: 'validation',
      };
    }
    if (file.size > MAX_FILE_SIZE) {
      return {
        message: `File too large. Maximum size is 50MB. Your file is ${(file.size / (1024 * 1024)).toFixed(1)}MB.`,
        type: 'validation',
      };
    }
    return null;
  };

  const onDrop = useCallback((acceptedFiles: File[]) => {
    setError(null);
    
    const file = acceptedFiles[0];
    if (!file) return;

    // Client-side validation
    const validationError = validateFile(file);
    if (validationError) {
      setError(validationError);
      setSelectedFile(null);
      return;
    }

    setSelectedFile(file);
  }, []);

  const onDropRejected = useCallback((fileRejections: FileRejection[]) => {
    const rejected = fileRejections[0];
    if (!rejected) return;

    const errorCode = rejected.errors[0]?.code;
    let message = 'Invalid file. Please try again.';

    if (errorCode === 'file-invalid-type') {
      message = 'Invalid file type. Please upload a PDF file.';
    } else if (errorCode === 'file-too-large') {
      message = 'File too large. Maximum size is 50MB.';
    }

    setError({ message, type: 'validation' });
    setSelectedFile(null);
  }, []);

  const handleUpload = async () => {
    if (!selectedFile) return;

    setUploading(true);
    setUploadProgress(0);
    setError(null);

    try {
      const response = await api.documents.upload(selectedFile, setUploadProgress);
      const { document_id } = response.data;
      
      // Navigate to the processing status page
      navigate(`/documents/${document_id}/status`);
    } catch (err) {
      console.error('Upload failed:', err);
      const axiosError = err as { response?: { status?: number }; message?: string };
      
      if (axiosError.response?.status === 413) {
        setError({
          message: 'File too large. Maximum size is 50MB.',
          type: 'validation',
        });
      } else if (!navigator.onLine || axiosError.message?.includes('Network Error')) {
        setError({
          message: 'Network error. Please check your connection and try again.',
          type: 'network',
        });
      } else {
        setError({
          message: 'Failed to upload document. Please try again.',
          type: 'upload',
        });
      }
    } finally {
      setUploading(false);
    }
  };

  const handleRetry = () => {
    setError(null);
    setSelectedFile(null);
    setUploadProgress(0);
  };

  const { getRootProps, getInputProps, isDragActive, open } = useDropzone({
    onDrop,
    onDropRejected,
    accept: {
      'application/pdf': ['.pdf'],
    },
    maxFiles: 1,
    maxSize: MAX_FILE_SIZE,
    disabled: uploading,
    noClick: !!selectedFile && !error,
  });

  return (
    <div className="max-w-2xl mx-auto" data-testid="upload-page">
      <h2 className="text-2xl font-bold text-gray-900 mb-6 text-center">
        Upload Sales Contract
      </h2>

      {error && (
        <div 
          className="mb-6 p-4 bg-red-50 border border-red-200 rounded-lg" 
          data-testid="upload-error"
          role="alert"
        >
          <div className="flex items-start gap-3">
            <XCircleIcon className="h-5 w-5 text-red-500 mt-0.5 flex-shrink-0" />
            <div className="flex-1">
              <p className="text-red-800">{error.message}</p>
              <button
                onClick={handleRetry}
                className="mt-3 inline-flex items-center gap-2 px-4 py-2 bg-red-100 hover:bg-red-200 text-red-800 rounded-md text-sm font-medium transition-colors"
                data-testid="retry-button"
              >
                <ArrowPathIcon className="h-4 w-4" />
                Try Again
              </button>
            </div>
          </div>
        </div>
      )}

      <div
        {...getRootProps()}
        className={`border-2 border-dashed rounded-lg p-12 text-center cursor-pointer transition-colors ${
          isDragActive
            ? 'border-blue-500 bg-blue-50'
            : uploading
            ? 'border-gray-200 bg-gray-50 cursor-not-allowed'
            : error?.type === 'validation'
            ? 'border-red-300 bg-red-50'
            : 'border-gray-300 hover:border-gray-400'
        }`}
        data-testid="dropzone"
        role="button"
        aria-label="File upload dropzone"
      >
        <input {...getInputProps()} data-testid="file-input" />
        
        <div className="flex flex-col items-center">
          {uploading ? (
            <>
              <div className="w-16 h-16 mb-4 relative" data-testid="progress-indicator">
                <svg className="w-16 h-16 transform -rotate-90" viewBox="0 0 36 36">
                  <path
                    className="text-gray-200"
                    d="M18 2.0845 a 15.9155 15.9155 0 0 1 0 31.831 a 15.9155 15.9155 0 0 1 0 -31.831"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="3"
                  />
                  <path
                    className="text-blue-600"
                    strokeDasharray={`${uploadProgress}, 100`}
                    d="M18 2.0845 a 15.9155 15.9155 0 0 1 0 31.831 a 15.9155 15.9155 0 0 1 0 -31.831"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="3"
                  />
                </svg>
                <span className="absolute inset-0 flex items-center justify-center text-sm font-medium">
                  {uploadProgress}%
                </span>
              </div>
              <p className="text-lg text-gray-600" data-testid="uploading-text">Uploading...</p>
            </>
          ) : selectedFile && !error ? (
            <>
              <DocumentIcon className="h-16 w-16 text-blue-500 mb-4" />
              <p className="text-lg text-gray-800 font-medium" data-testid="selected-file">
                {selectedFile.name}
              </p>
              <p className="text-sm text-gray-500 mt-1">
                {(selectedFile.size / (1024 * 1024)).toFixed(2)} MB
              </p>
              <button
                onClick={(e) => {
                  e.stopPropagation();
                  handleUpload();
                }}
                className="mt-6 px-6 py-2.5 bg-blue-600 hover:bg-blue-700 text-white rounded-lg font-medium transition-colors"
                data-testid="upload-button"
              >
                Upload Document
              </button>
              <button
                onClick={(e) => {
                  e.stopPropagation();
                  open();
                }}
                className="mt-3 text-sm text-gray-500 hover:text-gray-700 underline"
                data-testid="change-file-button"
              >
                Choose a different file
              </button>
            </>
          ) : (
            <>
              <ArrowUpTrayIcon className="h-16 w-16 text-gray-400 mb-4" />
              {isDragActive ? (
                <p className="text-lg text-blue-600" data-testid="drop-active-text">Drop the PDF here...</p>
              ) : (
                <>
                  <p className="text-lg text-gray-700 mb-2">
                    Drag & drop a sales contract here, or click to select
                  </p>
                  <p className="text-sm text-gray-500">
                    Supports PDF files up to 50MB
                  </p>
                </>
              )}
            </>
          )}
        </div>
      </div>

      <div className="mt-8 p-6 bg-white rounded-lg shadow">
        <h3 className="font-semibold text-gray-800 mb-4 flex items-center gap-2">
          <DocumentIcon className="h-5 w-5" />
          What we&apos;ll extract:
        </h3>
        <ul className="grid grid-cols-2 gap-3 text-sm text-gray-600">
          <li className="flex items-center gap-2">
            <span className="text-green-500">✓</span> Buyer & seller information
          </li>
          <li className="flex items-center gap-2">
            <span className="text-green-500">✓</span> Property address & details
          </li>
          <li className="flex items-center gap-2">
            <span className="text-green-500">✓</span> Purchase price & terms
          </li>
          <li className="flex items-center gap-2">
            <span className="text-green-500">✓</span> Key dates & deadlines
          </li>
          <li className="flex items-center gap-2">
            <span className="text-green-500">✓</span> Contingencies
          </li>
          <li className="flex items-center gap-2">
            <span className="text-green-500">✓</span> Financing details
          </li>
          <li className="flex items-center gap-2">
            <span className="text-green-500">✓</span> Agent & title company
          </li>
          <li className="flex items-center gap-2">
            <span className="text-green-500">✓</span> Inclusions & exclusions
          </li>
        </ul>
      </div>
    </div>
  );
};

export default UploadPage;
