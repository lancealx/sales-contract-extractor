import React, { useState } from 'react';
import { BrowserRouter as Router, Routes, Route } from 'react-router-dom';
import UploadView from './components/UploadView';
import ReviewView from './components/ReviewView';
import { ExtractionResult } from './types/contract';

function App() {
  const [extractionResult, setExtractionResult] = useState<ExtractionResult | null>(null);

  return (
    <Router>
      <div className="min-h-screen bg-gray-50">
        <header className="bg-blue-600 text-white py-4 px-6 shadow">
          <h1 className="text-2xl font-bold">Sales Contract Extractor</h1>
        </header>
        
        <main className="container mx-auto py-8 px-4">
          <Routes>
            <Route 
              path="/" 
              element={<UploadView onExtracted={setExtractionResult} />} 
            />
            <Route 
              path="/review/:contractId" 
              element={<ReviewView result={extractionResult} />} 
            />
          </Routes>
        </main>
      </div>
    </Router>
  );
}

export default App;
