import React from 'react';

interface ConfidenceBadgeProps {
  confidence: number;
}

const ConfidenceBadge: React.FC<ConfidenceBadgeProps> = ({ confidence }) => {
  let color = 'bg-red-100 text-red-800';
  let label = 'Low Confidence';
  
  if (confidence >= 0.8) {
    color = 'bg-green-100 text-green-800';
    label = 'High Confidence';
  } else if (confidence >= 0.5) {
    color = 'bg-yellow-100 text-yellow-800';
    label = 'Medium Confidence';
  }
  
  const percentage = Math.round(confidence * 100);
  
  return (
    <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium ${color}`}>
      {label} ({percentage}%)
    </span>
  );
};

export default ConfidenceBadge;
