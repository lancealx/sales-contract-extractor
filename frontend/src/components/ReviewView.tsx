import React, { useState } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import axios from 'axios';
import { ExtractionResult, Contract, FieldHighlight } from '../types/contract';
import FieldEditor from './FieldEditor';
import DocumentViewer from './DocumentViewer';
import ConfidenceBadge from './ConfidenceBadge';

interface ReviewViewProps {
  result: ExtractionResult | null;
}

const ReviewView: React.FC<ReviewViewProps> = ({ result }) => {
  const { contractId } = useParams<{ contractId: string }>();
  const navigate = useNavigate();
  const [isEditing, setIsEditing] = useState(false);
  const [editedContract, setEditedContract] = useState<Contract | undefined>(result?.contract);
  const [selectedField, setSelectedField] = useState<string | null>(null);
  const [highlights, setHighlights] = useState<FieldHighlight[]>([]);

  if (!result || !result.contract) {
    return (
      <div className="text-center py-12">
        <p className="text-gray-600">No extraction result found. Please upload a contract first.</p>
        <button
          onClick={() => navigate('/')}
          className="mt-4 px-4 py-2 bg-blue-600 text-white rounded hover:bg-blue-700"
        >
          Upload Contract
        </button>
      </div>
    );
  }

  const contract = editedContract || result.contract;
  const confidence = contract.confidence;

  const handleVerify = async () => {
    try {
      await axios.post(`/api/contracts/${contractId}/verify`, editedContract);
      alert('Contract verified successfully!');
      navigate('/');
    } catch (error) {
      console.error('Verification failed:', error);
      alert('Failed to verify contract. Please try again.');
    }
  };

  const handleFieldClick = (fieldName: string, value: string) => {
    setSelectedField(fieldName);
    // Find highlight for this field if available
    const highlight = highlights.find(h => h.field === fieldName);
    if (highlight && highlight.sourceText) {
      // Scroll to source in document viewer
      console.log('Scrolling to source:', highlight.sourceText);
    }
  };

  return (
    <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
      {/* Left panel - Extracted data */}
      <div className="bg-white rounded-lg shadow p-6">
        <div className="flex justify-between items-center mb-4">
          <h2 className="text-xl font-bold">Extracted Data</h2>
          <div className="flex items-center gap-2">
            <ConfidenceBadge confidence={confidence} />
            <button
              onClick={() => setIsEditing(!isEditing)}
              className="px-3 py-1 text-sm border rounded hover:bg-gray-100"
            >
              {isEditing ? 'Done' : 'Edit'}
            </button>
          </div>
        </div>

        <FieldEditor
          contract={contract}
          isEditing={isEditing}
          onChange={setEditedContract}
          onFieldClick={handleFieldClick}
          selectedField={selectedField}
        />

        <div className="mt-6 flex gap-3">
          <button
            onClick={handleVerify}
            className="flex-1 px-4 py-2 bg-green-600 text-white rounded hover:bg-green-700"
          >
            ✓ Verify & Save
          </button>
          <button
            onClick={() => navigate('/')}
            className="px-4 py-2 border rounded hover:bg-gray-100"
          >
            Cancel
          </button>
        </div>
      </div>

      {/* Right panel - Document viewer */}
      <div className="bg-white rounded-lg shadow p-6">
        <h2 className="text-xl font-bold mb-4">Source Document</h2>
        <DocumentViewer
          rawText={result.raw_text}
          highlights={highlights}
          selectedField={selectedField}
        />
      </div>
    </div>
  );
};

export default ReviewView;
