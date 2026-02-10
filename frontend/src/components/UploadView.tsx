import React, { useCallback } from 'react';
import { useDropzone } from 'react-dropzone';
import axios from 'axios';
import { ExtractionResult } from '../types/contract';

interface UploadViewProps {
  onExtracted: (result: ExtractionResult) => void;
}

const UploadView: React.FC<UploadViewProps> = ({ onExtracted }) => {
  const onDrop = useCallback(async (acceptedFiles: File[]) => {
    const file = acceptedFiles[0];
    if (!file) return;

    const formData = new FormData();
    formData.append('file', file);

    try {
      const response = await axios.post('/api/extract', formData, {
        headers: { 'Content-Type': 'multipart/form-data' }
      });
      onExtracted(response.data);
    } catch (error) {
      console.error('Extraction failed:', error);
      alert('Failed to extract contract data. Please try again.');
    }
  }, [onExtracted]);

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept: {
      'application/pdf': ['.pdf'],
      'image/*': ['.png', '.jpg', '.jpeg', '.tiff']
    },
    maxFiles: 1
  });

  return (
    <div className="max-w-2xl mx-auto">
      <div
        {...getRootProps()}
        className={`border-2 border-dashed rounded-lg p-12 text-center cursor-pointer transition-colors ${
          isDragActive ? 'border-blue-500 bg-blue-50' : 'border-gray-300 hover:border-gray-400'
        }`}
      >
        <input {...getInputProps()} />
        <div className="text-6xl mb-4">📄</div>
        {isDragActive ? (
          <p className="text-lg text-blue-600">Drop the contract here...</p>
        ) : (
          <div>
            <p className="text-lg text-gray-700 mb-2">
              Drag & drop a sales contract here, or click to select
            </p>
            <p className="text-sm text-gray-500">
              Supports PDF, PNG, JPG, TIFF
            </p>
          </div>
        )}
      </div>

      <div className="mt-8 p-4 bg-white rounded-lg shadow">
        <h3 className="font-semibold text-gray-800 mb-2">What we'll extract:</h3>
        <ul className="grid grid-cols-2 gap-2 text-sm text-gray-600">
          <li>✓ Buyer & seller information</li>
          <li>✓ Property address & details</li>
          <li>✓ Purchase price & terms</li>
          <li>✓ Key dates & deadlines</li>
          <li>✓ Contingencies</li>
          <li>✓ Financing details</li>
        </ul>
      </div>
    </div>
  );
};

export default UploadView;
