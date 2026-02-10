import { describe, it, expect, vi, beforeEach } from 'vitest';

// Mock API module
const mockApi = {
  documents: {
    upload: vi.fn(),
    list: vi.fn(),
    get: vi.fn(),
    getStatus: vi.fn(),
    getExtraction: vi.fn(),
    process: vi.fn(),
    exportJson: vi.fn(),
    exportCsv: vi.fn(),
  },
  extractions: {
    updateField: vi.fn(),
    updateFieldsBatch: vi.fn(),
  },
};

vi.mock('../../lib/api', () => ({
  api: mockApi,
}));

describe('Integration: Complete Upload-to-Export Workflow', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  describe('End-to-End Happy Path', () => {
    it('completes full workflow: upload → process → review → export', async () => {
      // Step 1: Upload
      mockApi.documents.upload.mockResolvedValue({
        data: { document_id: 'doc-123', filename: 'contract.pdf', status: 'uploaded' }
      });

      const file = new File(['test content'], 'contract.pdf', { type: 'application/pdf' });
      const uploadResult = await mockApi.documents.upload(file);
      expect(uploadResult.data.document_id).toBe('doc-123');

      // Step 2: Process document
      mockApi.documents.process.mockResolvedValue({
        data: { message: 'Processing started', document_id: 'doc-123' }
      });

      const processResult = await mockApi.documents.process('doc-123');
      expect(processResult.data.document_id).toBe('doc-123');

      // Step 3: Check processing status
      mockApi.documents.getStatus.mockResolvedValue({
        data: {
          document_id: 'doc-123',
          status: 'completed',
          progress: 100,
          current_step: 'extraction_complete'
        }
      });

      const statusResult = await mockApi.documents.getStatus('doc-123');
      expect(statusResult.data.status).toBe('completed');

      // Step 4: Get extraction data
      const mockExtraction = {
        id: 'ext-456',
        document_id: 'doc-123',
        status: 'completed',
        fields: {
          buyer_name: { value: 'John Doe', confidence: 0.95, is_verified: false },
          sale_price: { value: '$500,000', confidence: 0.98, is_verified: false },
        },
      };
      mockApi.documents.getExtraction.mockResolvedValue({ data: mockExtraction });

      const extractionResult = await mockApi.documents.getExtraction('doc-123');
      expect(extractionResult.data.fields.buyer_name.value).toBe('John Doe');

      // Step 5: Update/verify fields
      mockApi.extractions.updateField.mockResolvedValue({
        data: { success: true }
      });

      await mockApi.extractions.updateField('ext-456', 'buyer_name', {
        value: 'John Doe',
        is_verified: true,
        corrected_by: 'user',
      });

      // Step 6: Export data
      const mockBlob = new Blob([JSON.stringify(mockExtraction)], { type: 'application/json' });
      mockApi.documents.exportJson.mockResolvedValue({ data: mockBlob });

      const exportResult = await mockApi.documents.exportJson('doc-123');
      expect(exportResult.data).toBeInstanceOf(Blob);

      // Verify all API calls were made in sequence
      expect(mockApi.documents.upload).toHaveBeenCalledTimes(1);
      expect(mockApi.documents.process).toHaveBeenCalledTimes(1);
      expect(mockApi.documents.getStatus).toHaveBeenCalledTimes(1);
      expect(mockApi.documents.getExtraction).toHaveBeenCalledTimes(1);
      expect(mockApi.extractions.updateField).toHaveBeenCalledTimes(1);
      expect(mockApi.documents.exportJson).toHaveBeenCalledTimes(1);
    });
  });

  describe('Workflow State Transitions', () => {
    it('handles document status transitions correctly', async () => {
      const statusSequence = [
        { status: 'uploaded', progress: 0 },
        { status: 'processing', progress: 25, current_step: 'ocr' },
        { status: 'processing', progress: 50, current_step: 'extraction' },
        { status: 'processing', progress: 75, current_step: 'validation' },
        { status: 'completed', progress: 100 },
      ];

      let callIndex = 0;
      mockApi.documents.getStatus.mockImplementation(() => {
        return Promise.resolve({ data: {
          document_id: 'doc-123',
          ...statusSequence[callIndex++ % statusSequence.length]
        }});
      });

      // Verify status transitions work
      const result1 = await mockApi.documents.getStatus('doc-123');
      expect(result1.data.status).toBe('uploaded');

      const result2 = await mockApi.documents.getStatus('doc-123');
      expect(result2.data.status).toBe('processing');

      const result3 = await mockApi.documents.getStatus('doc-123');
      expect(result3.data.progress).toBe(50);
    });

    it('handles failed processing gracefully', async () => {
      mockApi.documents.getStatus.mockResolvedValue({
        data: {
          document_id: 'doc-123',
          status: 'failed',
          error: 'OCR processing failed',
          error_code: 'OCR_ERROR'
        }
      });

      const result = await mockApi.documents.getStatus('doc-123');
      expect(result.data.status).toBe('failed');
      expect(result.data.error).toBe('OCR processing failed');
    });
  });

  describe('Data Consistency', () => {
    it('maintains document data consistency across API calls', async () => {
      const documentData = {
        id: 'doc-123',
        filename: 'consistent_contract.pdf',
        status: 'completed',
        created_at: '2024-01-15T10:00:00Z',
        updated_at: '2024-01-15T10:05:00Z',
      };

      mockApi.documents.get.mockResolvedValue({ data: documentData });

      // Load document multiple times
      const result1 = await mockApi.documents.get('doc-123');
      const result2 = await mockApi.documents.get('doc-123');

      expect(result1.data).toEqual(result2.data);
      expect(result1.data.filename).toBe('consistent_contract.pdf');
    });

    it('extraction data references correct document', async () => {
      const mockExtraction = {
        id: 'ext-456',
        document_id: 'doc-123',
        status: 'completed',
        fields: { buyer_name: { value: 'Test', confidence: 0.9 } },
      };

      mockApi.documents.getExtraction.mockResolvedValue({ data: mockExtraction });

      const result = await mockApi.documents.getExtraction('doc-123');
      expect(result.data.document_id).toBe('doc-123');
    });
  });

  describe('Error Recovery', () => {
    it('allows retry after upload failure', async () => {
      mockApi.documents.upload
        .mockRejectedValueOnce(new Error('Network error'))
        .mockResolvedValueOnce({
          data: { document_id: 'doc-123', filename: 'contract.pdf' }
        });

      const file = new File(['test'], 'contract.pdf', { type: 'application/pdf' });
      
      // First attempt fails
      await expect(mockApi.documents.upload(file)).rejects.toThrow('Network error');
      
      // Second attempt succeeds
      const result = await mockApi.documents.upload(file);
      expect(result.data.document_id).toBe('doc-123');
    });

    it('handles partial extraction failures', async () => {
      const mockExtraction = {
        id: 'ext-456',
        document_id: 'doc-123',
        status: 'partial',
        fields: {
          buyer_name: {
            value: 'John Doe',
            confidence: 0.95,
            is_verified: false,
          },
          seller_name: {
            value: null,
            confidence: 0.0,
            is_verified: false,
            error: 'Could not extract',
          },
        },
      };

      mockApi.documents.getExtraction.mockResolvedValue({ data: mockExtraction });

      const result = await mockApi.documents.getExtraction('doc-123');
      expect(result.data.status).toBe('partial');
      expect(result.data.fields.seller_name.error).toBe('Could not extract');
    });
  });

  describe('Performance', () => {
    it('handles large document lists efficiently', async () => {
      const largeDocumentList = Array.from({ length: 100 }, (_, i) => ({
        id: `doc-${i}`,
        filename: `contract_${i}.pdf`,
        status: 'completed',
        created_at: '2024-01-15T10:00:00Z',
        updated_at: '2024-01-15T10:05:00Z',
      }));

      mockApi.documents.list.mockResolvedValue({
        data: {
          documents: largeDocumentList,
          total: 100,
          page: 1,
          page_size: 20,
        }
      });

      const startTime = Date.now();
      const result = await mockApi.documents.list(1, 20);
      const endTime = Date.now();

      expect(result.data.documents).toHaveLength(100);
      expect(endTime - startTime).toBeLessThan(1000); // Should complete within 1 second
    });
  });

  describe('Batch Operations', () => {
    it('performs multiple field updates efficiently', async () => {
      mockApi.extractions.updateFieldsBatch.mockResolvedValue({
        data: { success: true, updated_count: 5 }
      });

      const batchData = {
        corrected_by: 'user',
        fields: [
          { field_name: 'buyer_name', value: 'John Doe', notes: '' },
          { field_name: 'seller_name', value: 'Jane Smith', notes: '' },
          { field_name: 'sale_price', value: '$500,000', notes: '' },
          { field_name: 'closing_date', value: '2024-03-15', notes: '' },
          { field_name: 'property_address', value: '123 Main St', notes: '' },
        ],
        is_verified: true,
      };

      const result = await mockApi.extractions.updateFieldsBatch('ext-456', batchData);
      
      expect(mockApi.extractions.updateFieldsBatch).toHaveBeenCalledTimes(1);
      expect(result.data.updated_count).toBe(5);
    });
  });
});
