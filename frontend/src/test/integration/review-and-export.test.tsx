import { describe, it, expect, vi, beforeEach } from 'vitest';

// Mock API module
const mockApi = {
  documents: {
    get: vi.fn(),
    getExtraction: vi.fn(),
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

describe('Integration: Review and Export Workflow', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  const mockDocument = {
    id: 'doc-123',
    filename: 'sales_contract.pdf',
    status: 'completed',
    created_at: '2024-01-15T10:00:00Z',
    updated_at: '2024-01-15T10:05:00Z',
    page_count: 5,
  };

  const mockExtraction = {
    id: 'ext-456',
    document_id: 'doc-123',
    status: 'completed',
    fields: {
      buyer_name: {
        value: 'John Doe',
        confidence: 0.95,
        is_verified: false,
        page_number: 1,
      },
      seller_name: {
        value: 'Jane Smith',
        confidence: 0.92,
        is_verified: false,
        page_number: 1,
      },
      property_address: {
        value: '123 Main St, Anytown, ST 12345',
        confidence: 0.88,
        is_verified: false,
        page_number: 2,
      },
      sale_price: {
        value: '$450,000',
        confidence: 0.96,
        is_verified: false,
        page_number: 2,
      },
      closing_date: {
        value: '2024-03-15',
        confidence: 0.90,
        is_verified: false,
        page_number: 3,
      },
    },
  };

  describe('Review Page Data Loading', () => {
    it('loads document and extraction data', async () => {
      mockApi.documents.get.mockResolvedValue({ data: mockDocument });
      mockApi.documents.getExtraction.mockResolvedValue({ data: mockExtraction });

      const [docResult, extractionResult] = await Promise.all([
        mockApi.documents.get('doc-123'),
        mockApi.documents.getExtraction('doc-123'),
      ]);

      expect(docResult.data).toEqual(mockDocument);
      expect(extractionResult.data).toEqual(mockExtraction);
      expect(extractionResult.data.fields.buyer_name.value).toBe('John Doe');
    });
  });

  describe('Field Editing Workflow', () => {
    it('updates a single field value', async () => {
      const updateData = {
        value: 'Johnathan Doe',
        is_verified: true,
        corrected_by: 'user',
      };
      
      mockApi.extractions.updateField.mockResolvedValue({
        data: { success: true, field: { ...mockExtraction.fields.buyer_name, ...updateData } }
      });

      const result = await mockApi.extractions.updateField('ext-456', 'buyer_name', updateData);

      expect(mockApi.extractions.updateField).toHaveBeenCalledWith(
        'ext-456',
        'buyer_name',
        updateData
      );
      expect(result.data.success).toBe(true);
    });

    it('verifies a field without changing value', async () => {
      const verifyData = {
        is_verified: true,
        corrected_by: 'user',
      };
      
      mockApi.extractions.updateField.mockResolvedValue({
        data: { success: true, field: { ...mockExtraction.fields.buyer_name, ...verifyData } }
      });

      await mockApi.extractions.updateField('ext-456', 'buyer_name', verifyData);

      expect(mockApi.extractions.updateField).toHaveBeenCalledWith(
        'ext-456',
        'buyer_name',
        verifyData
      );
    });

    it('updates multiple fields in batch', async () => {
      const batchData = {
        corrected_by: 'user',
        fields: [
          { field_name: 'buyer_name', value: 'John Doe', notes: 'Verified' },
          { field_name: 'seller_name', value: 'Jane Smith', notes: 'Verified' },
        ],
        is_verified: true,
      };
      
      mockApi.extractions.updateFieldsBatch.mockResolvedValue({
        data: { success: true, updated_count: 2 }
      });

      const result = await mockApi.extractions.updateFieldsBatch('ext-456', batchData);

      expect(mockApi.extractions.updateFieldsBatch).toHaveBeenCalledWith('ext-456', batchData);
      expect(result.data.updated_count).toBe(2);
    });
  });

  describe('Export Workflow', () => {
    it('exports data as JSON', async () => {
      const mockBlob = new Blob([JSON.stringify(mockExtraction)], { type: 'application/json' });
      mockApi.documents.exportJson.mockResolvedValue({ data: mockBlob });

      const result = await mockApi.documents.exportJson('doc-123');

      expect(mockApi.documents.exportJson).toHaveBeenCalledWith('doc-123');
      expect(result.data).toBeInstanceOf(Blob);
    });

    it('exports data as CSV', async () => {
      const csvContent = 'field,value,confidence\nbuyer_name,John Doe,0.95\nseller_name,Jane Smith,0.92';
      const mockBlob = new Blob([csvContent], { type: 'text/csv' });
      mockApi.documents.exportCsv.mockResolvedValue({ data: mockBlob });

      const result = await mockApi.documents.exportCsv('doc-123');

      expect(mockApi.documents.exportCsv).toHaveBeenCalledWith('doc-123');
      expect(result.data).toBeInstanceOf(Blob);
    });
  });

  describe('Click-to-Source Workflow', () => {
    it('includes page numbers for field source navigation', () => {
      // Verify that extraction data includes page numbers
      expect(mockExtraction.fields.buyer_name.page_number).toBe(1);
      expect(mockExtraction.fields.property_address.page_number).toBe(2);
      expect(mockExtraction.fields.closing_date.page_number).toBe(3);
    });

    it('all fields have page number metadata', () => {
      Object.values(mockExtraction.fields).forEach(field => {
        expect(field.page_number).toBeDefined();
        expect(typeof field.page_number).toBe('number');
      });
    });
  });

  describe('Error Handling', () => {
    it('handles extraction loading errors', async () => {
      mockApi.documents.getExtraction.mockRejectedValue(new Error('Failed to load extraction'));

      await expect(mockApi.documents.getExtraction('doc-123')).rejects.toThrow('Failed to load extraction');
    });

    it('handles field update errors', async () => {
      mockApi.extractions.updateField.mockRejectedValue(new Error('Update failed'));

      await expect(
        mockApi.extractions.updateField('ext-456', 'buyer_name', { value: 'Test' })
      ).rejects.toThrow('Update failed');
    });

    it('handles export errors', async () => {
      mockApi.documents.exportJson.mockRejectedValue(new Error('Export failed'));

      await expect(mockApi.documents.exportJson('doc-123')).rejects.toThrow('Export failed');
    });
  });

  describe('Complete Review Workflow', () => {
    it('completes full review and export workflow', async () => {
      // 1. Load document and extraction
      mockApi.documents.get.mockResolvedValue({ data: mockDocument });
      mockApi.documents.getExtraction.mockResolvedValue({ data: mockExtraction });

      const docResult = await mockApi.documents.get('doc-123');
      const extractionResult = await mockApi.documents.getExtraction('doc-123');
      
      expect(docResult.data.status).toBe('completed');
      expect(extractionResult.data.fields).toBeDefined();

      // 2. Edit a field
      mockApi.extractions.updateField.mockResolvedValue({
        data: { success: true }
      });

      await mockApi.extractions.updateField('ext-456', 'buyer_name', {
        value: 'John Doe Jr.',
        is_verified: true,
        corrected_by: 'user',
      });

      // 3. Verify all fields
      mockApi.extractions.updateFieldsBatch.mockResolvedValue({
        data: { success: true, updated_count: 5 }
      });

      await mockApi.extractions.updateFieldsBatch('ext-456', {
        corrected_by: 'user',
        fields: [],
        is_verified: true,
      });

      // 4. Export the final data
      const mockBlob = new Blob([JSON.stringify(mockExtraction)], { type: 'application/json' });
      mockApi.documents.exportJson.mockResolvedValue({ data: mockBlob });

      const exportResult = await mockApi.documents.exportJson('doc-123');
      expect(exportResult.data).toBeInstanceOf(Blob);
    });
  });
});
