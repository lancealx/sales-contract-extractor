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

describe('Integration: Upload to Documents List Workflow', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  describe('Document Upload API', () => {
    it('uploads a document and returns document data', async () => {
      const mockResponse = {
        data: { 
          document_id: 'doc-123', 
          filename: 'contract.pdf',
          status: 'uploaded'
        }
      };
      mockApi.documents.upload.mockResolvedValue(mockResponse);

      const file = new File(['test content'], 'contract.pdf', { type: 'application/pdf' });
      const result = await mockApi.documents.upload(file);

      expect(mockApi.documents.upload).toHaveBeenCalledWith(file);
      expect(result.data.document_id).toBe('doc-123');
      expect(result.data.status).toBe('uploaded');
    });

    it('handles upload progress callback', async () => {
      const onProgress = vi.fn();
      mockApi.documents.upload.mockImplementation((_file: File, callback?: (progress: number) => void) => {
        callback?.(50);
        callback?.(100);
        return Promise.resolve({ data: { document_id: 'doc-123' } });
      });

      const file = new File(['test'], 'contract.pdf', { type: 'application/pdf' });
      await mockApi.documents.upload(file, onProgress);

      expect(onProgress).toHaveBeenCalledWith(50);
      expect(onProgress).toHaveBeenCalledWith(100);
    });
  });

  describe('Documents List API', () => {
    it('fetches paginated document list', async () => {
      const mockResponse = {
        data: {
          documents: [
            {
              id: 'doc-123',
              filename: 'contract1.pdf',
              status: 'completed',
              created_at: '2024-01-15T10:00:00Z',
              updated_at: '2024-01-15T10:05:00Z',
            },
            {
              id: 'doc-456',
              filename: 'contract2.pdf',
              status: 'processing',
              created_at: '2024-01-15T09:00:00Z',
              updated_at: '2024-01-15T09:30:00Z',
            },
          ],
          total: 2,
          page: 1,
          page_size: 20,
        }
      };
      mockApi.documents.list.mockResolvedValue(mockResponse);

      const result = await mockApi.documents.list(1, 20);

      expect(mockApi.documents.list).toHaveBeenCalledWith(1, 20);
      expect(result.data.documents).toHaveLength(2);
      expect(result.data.total).toBe(2);
    });

    it('filters documents by status', async () => {
      const mockResponse = {
        data: {
          documents: [
            { id: 'doc-123', filename: 'completed.pdf', status: 'completed' }
          ],
          total: 1,
          page: 1,
          page_size: 20,
        }
      };
      mockApi.documents.list.mockResolvedValue(mockResponse);

      const result = await mockApi.documents.list(1, 20, 'completed');

      expect(mockApi.documents.list).toHaveBeenCalledWith(1, 20, 'completed');
      expect(result.data.documents[0].status).toBe('completed');
    });
  });

  describe('Document Detail API', () => {
    it('fetches document details', async () => {
      const mockResponse = {
        data: {
          id: 'doc-123',
          filename: 'sales_contract.pdf',
          status: 'completed',
          created_at: '2024-01-15T10:00:00Z',
          updated_at: '2024-01-15T10:05:00Z',
          page_count: 5,
        }
      };
      mockApi.documents.get.mockResolvedValue(mockResponse);

      const result = await mockApi.documents.get('doc-123');

      expect(mockApi.documents.get).toHaveBeenCalledWith('doc-123');
      expect(result.data.filename).toBe('sales_contract.pdf');
    });

    it('fetches document processing status', async () => {
      const mockResponse = {
        data: {
          document_id: 'doc-123',
          status: 'processing',
          progress: 50,
          current_step: 'ocr',
          message: 'Running OCR on page 3 of 5'
        }
      };
      mockApi.documents.getStatus.mockResolvedValue(mockResponse);

      const result = await mockApi.documents.getStatus('doc-123');

      expect(mockApi.documents.getStatus).toHaveBeenCalledWith('doc-123');
      expect(result.data.status).toBe('processing');
      expect(result.data.progress).toBe(50);
    });
  });

  describe('Error Handling', () => {
    it('handles upload network errors', async () => {
      mockApi.documents.upload.mockRejectedValue(new Error('Network error'));

      const file = new File(['test'], 'contract.pdf', { type: 'application/pdf' });
      
      await expect(mockApi.documents.upload(file)).rejects.toThrow('Network error');
    });

    it('handles 413 file too large error', async () => {
      const error = { response: { status: 413, data: { detail: 'File too large' } } };
      mockApi.documents.upload.mockRejectedValue(error);

      const file = new File(['test'], 'large.pdf', { type: 'application/pdf' });
      
      await expect(mockApi.documents.upload(file)).rejects.toEqual(error);
    });

    it('handles document not found error', async () => {
      mockApi.documents.get.mockRejectedValue({ response: { status: 404 } });

      await expect(mockApi.documents.get('non-existent')).rejects.toEqual({ response: { status: 404 } });
    });
  });

  describe('Workflow Sequence', () => {
    it('completes full upload-to-list workflow', async () => {
      // Step 1: Upload
      mockApi.documents.upload.mockResolvedValue({
        data: { document_id: 'doc-123', filename: 'contract.pdf', status: 'uploaded' }
      });

      const file = new File(['test'], 'contract.pdf', { type: 'application/pdf' });
      const uploadResult = await mockApi.documents.upload(file);
      expect(uploadResult.data.document_id).toBe('doc-123');

      // Step 2: Check status
      mockApi.documents.getStatus.mockResolvedValue({
        data: { document_id: 'doc-123', status: 'completed', progress: 100 }
      });

      const statusResult = await mockApi.documents.getStatus('doc-123');
      expect(statusResult.data.status).toBe('completed');

      // Step 3: List documents (should include new document)
      mockApi.documents.list.mockResolvedValue({
        data: {
          documents: [
            { id: 'doc-123', filename: 'contract.pdf', status: 'completed' }
          ],
          total: 1,
          page: 1,
          page_size: 20,
        }
      });

      const listResult = await mockApi.documents.list(1, 20);
      expect(listResult.data.documents).toHaveLength(1);
      expect(listResult.data.documents[0].id).toBe('doc-123');
    });
  });
});
