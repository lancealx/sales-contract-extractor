import React, { useCallback, useState } from 'react';
import { useDropzone } from 'react-dropzone';
import { useNavigate } from 'react-router-dom';
import { api } from '../lib/api';
import { ArrowUpTrayIcon, DocumentIcon } from '@heroicons/react/24/outline';

const UploadPage: React.FC = () => {
  const navigate = useNavigate();
  const [uploading, setUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [error, setError] = useState<string | null>(null);

  const onDrop = useCallback(async (acceptedFiles: File[]) => {
    const file = acceptedFiles[0];
    if (!file) return;

    setUploading(true);
    setUploadProgress(0);
    setError(null);

    try {
      const response = await api.documents.upload(file, setUploadProgress);
      const { document_id } = response.data;
      
      // Navigate to the document detail page
      navigate(`/documents/${document_id}`);
    } catch (err) {
      console.error('Upload failed:', err);
      setError('Failed to upload document. Please try again.');
    } finally {
      setUploading(false);
    }
  }, [navigate]);

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept: {
      'application/pdf': ['.pdf'],
    },
    maxFiles: 1,
    disabled: uploading,
  });

  return (
    <div className="max-w-2xl mx-auto">
      <h2 className="text-2xl font-bold text-gray-900 mb-6 text-center">
        Upload Sales Contract
      </h2>

      {error && (
        <div className="mb-6 p-4 bg-red-50 border border-red-200 rounded-lg text-red-800">
          {error}
        </div>
      )}

      <div
        {...getRootProps()}
        className={`border-2 border-dashed rounded-lg p-12 text-center cursor-pointer transition-colors ${
          isDragActive
            ? 'border-blue-500 bg-blue-50'
            : uploading
            ? 'border-gray-200 bg-gray-50 cursor-not-allowed'
            : 'border-gray-300 hover:border-gray-400'
        }`}
      >
        <input {...getInputProps()} />
        
        <div className="flex flex-col items-center">
          {uploading ? (
            <>
              <div className="w-16 h-16 mb-4 relative">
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
              <p className="text-lg text-gray-600">Uploading...</p>
            </>
          ) : (
            <>
              <ArrowUpTrayIcon className="h-16 w-16 text-gray-400 mb-4" />
              {isDragActive ? (
                <p className="text-lg text-blue-600">Drop the PDF here...</p>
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
          What we'll extract:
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
