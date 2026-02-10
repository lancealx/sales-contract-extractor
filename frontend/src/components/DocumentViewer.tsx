import React, { useRef, useEffect } from 'react';
import { FieldHighlight } from '../types/contract';

interface DocumentViewerProps {
  rawText?: string;
  highlights: FieldHighlight[];
  selectedField: string | null;
}

const DocumentViewer: React.FC<DocumentViewerProps> = ({
  rawText,
  highlights,
  selectedField
}) => {
  const containerRef = useRef<HTMLDivElement>(null);

  // Scroll to highlighted text when field is selected
  useEffect(() => {
    if (selectedField && containerRef.current) {
      const highlight = highlights.find(h => h.field === selectedField);
      if (highlight?.sourceText) {
        // Find and scroll to the source text
        const elements = containerRef.current.querySelectorAll('.source-highlight');
        elements.forEach(el => {
          if (el.textContent?.includes(highlight.sourceText || '')) {
            el.scrollIntoView({ behavior: 'smooth', block: 'center' });
          }
        });
      }
    }
  }, [selectedField, highlights]);

  if (!rawText) {
    return (
      <div className="h-96 flex items-center justify-center text-gray-400">
        No document text available
      </div>
    );
  }

  // Split text by pages
  const pages = rawText.split(/--- Page \d+ ---/).filter(p => p.trim());

  return (
    <div
      ref={containerRef}
      className="h-[600px] overflow-y-auto bg-gray-100 p-4 rounded font-mono text-sm"
    >
      {pages.length > 0 ? (
        pages.map((page, idx) => (
          <div key={idx} className="mb-4 bg-white p-4 shadow-sm">
            <div className="text-xs text-gray-400 mb-2 border-b pb-1">Page {idx + 1}</div>
            <pre className="whitespace-pre-wrap text-gray-800">
              {page.split('\n').map((line, lineIdx) => {
                // Check if this line should be highlighted
                const shouldHighlight = highlights.some(h => 
                  selectedField === h.field && h.sourceText && line.includes(h.sourceText)
                );
                
                return (
                  <div
                    key={lineIdx}
                    className={`${shouldHighlight ? 'source-highlight bg-yellow-200' : ''}`}
                  >
                    {line || ' '}
                  </div>
                );
              })}
            </pre>
          </div>
        ))
      ) : (
        <pre className="whitespace-pre-wrap text-gray-800 bg-white p-4 shadow-sm">
          {rawText}
        </pre>
      )}
    </div>
  );
};

export default DocumentViewer;
