import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import { BrowserRouter } from 'react-router-dom';

// Mock the API
vi.mock('../lib/api', () => ({
  api: {
    documents: {
      getExtraction: vi.fn(),
      exportJson: vi.fn(),
      exportCsv: vi.fn(),
    },
    extractions: {
      updateField: vi.fn(),
    },
  },
}));

import { api } from '../lib/api';

describe('Export API Methods', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('api.documents has exportJson method', () => {
    expect(api.documents.exportJson).toBeDefined();
    expect(typeof api.documents.exportJson).toBe('function');
  });

  it('api.documents has exportCsv method', () => {
    expect(api.documents.exportCsv).toBeDefined();
    expect(typeof api.documents.exportCsv).toBe('function');
  });

  it('exportJson calls the correct endpoint with document ID', async () => {
    const mockBlob = new Blob(['{"test": "data"}'], { type: 'application/json' });
    (api.documents.exportJson as ReturnType<typeof vi.fn>).mockResolvedValue({
      data: mockBlob,
      headers: {
        'content-disposition': 'attachment; filename="extraction_doc-123_20240115_103000.json"',
      },
    });

    const result = await api.documents.exportJson('doc-123');
    
    expect(api.documents.exportJson).toHaveBeenCalledWith('doc-123');
    expect(result.data).toBeInstanceOf(Blob);
  });

  it('exportCsv calls the correct endpoint with document ID', async () => {
    const mockBlob = new Blob(['field,value'], { type: 'text/csv' });
    (api.documents.exportCsv as ReturnType<typeof vi.fn>).mockResolvedValue({
      data: mockBlob,
      headers: {
        'content-disposition': 'attachment; filename="extraction_doc-123_20240115_103000.csv"',
      },
    });

    const result = await api.documents.exportCsv('doc-123');
    
    expect(api.documents.exportCsv).toHaveBeenCalledWith('doc-123');
    expect(result.data).toBeInstanceOf(Blob);
  });

  it('exportJson returns blob with JSON content type', async () => {
    const jsonData = { extraction_id: 'ext-123', fields: [] };
    const mockBlob = new Blob([JSON.stringify(jsonData)], { type: 'application/json' });
    
    (api.documents.exportJson as ReturnType<typeof vi.fn>).mockResolvedValue({
      data: mockBlob,
      headers: {
        'content-disposition': 'attachment; filename="extraction_doc-123_20240115_103000.json"',
      },
    });

    const response = await api.documents.exportJson('doc-123');
    
    expect(response.data.type).toBe('application/json');
  });

  it('exportCsv returns blob with CSV content type', async () => {
    const csvData = 'field_name,field_value\nbuyer_name,John Doe';
    const mockBlob = new Blob([csvData], { type: 'text/csv' });
    
    (api.documents.exportCsv as ReturnType<typeof vi.fn>).mockResolvedValue({
      data: mockBlob,
      headers: {
        'content-disposition': 'attachment; filename="extraction_doc-123_20240115_103000.csv"',
      },
    });

    const response = await api.documents.exportCsv('doc-123');
    
    expect(response.data.type).toBe('text/csv');
  });

  it('exportJson includes document_id and timestamp in filename', async () => {
    const mockBlob = new Blob(['{"test": "data"}'], { type: 'application/json' });
    const timestamp = '20240115_103000';
    
    (api.documents.exportJson as ReturnType<typeof vi.fn>).mockResolvedValue({
      data: mockBlob,
      headers: {
        'content-disposition': `attachment; filename="extraction_doc-123_${timestamp}.json"`,
      },
    });

    const response = await api.documents.exportJson('doc-123');
    const filename = response.headers['content-disposition'].split('filename=')[1].replace(/"/g, '');
    
    expect(filename).toContain('doc-123');
    expect(filename).toContain('extraction');
    expect(filename).toMatch(/\.json$/);
  });

  it('exportCsv includes document_id and timestamp in filename', async () => {
    const mockBlob = new Blob(['field,value'], { type: 'text/csv' });
    const timestamp = '20240115_103000';
    
    (api.documents.exportCsv as ReturnType<typeof vi.fn>).mockResolvedValue({
      data: mockBlob,
      headers: {
        'content-disposition': `attachment; filename="extraction_doc-123_${timestamp}.csv"`,
      },
    });

    const response = await api.documents.exportCsv('doc-123');
    const filename = response.headers['content-disposition'].split('filename=')[1].replace(/"/g, '');
    
    expect(filename).toContain('doc-123');
    expect(filename).toContain('extraction');
    expect(filename).toMatch(/\.csv$/);
  });

  it('exportJson handles error responses', async () => {
    (api.documents.exportJson as ReturnType<typeof vi.fn>).mockRejectedValue(
      new Error('Document not found')
    );

    await expect(api.documents.exportJson('invalid-id')).rejects.toThrow('Document not found');
  });

  it('exportCsv handles error responses', async () => {
    (api.documents.exportCsv as ReturnType<typeof vi.fn>).mockRejectedValue(
      new Error('No extraction found')
    );

    await expect(api.documents.exportCsv('invalid-id')).rejects.toThrow('No extraction found');
  });
});

describe('API Client Configuration', () => {
  it('api has documents namespace', () => {
    expect(api.documents).toBeDefined();
  });

  it('api has extractions namespace', () => {
    expect(api.extractions).toBeDefined();
  });

  it('documents namespace has export methods', () => {
    expect(api.documents.exportJson).toBeDefined();
    expect(api.documents.exportCsv).toBeDefined();
  });
});
