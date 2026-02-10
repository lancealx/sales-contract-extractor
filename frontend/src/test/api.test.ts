import { describe, it, expect, vi, beforeEach } from 'vitest';

// Mock axios
vi.mock('axios', () => ({
  default: {
    create: vi.fn(() => ({
      get: vi.fn(),
      post: vi.fn(),
      patch: vi.fn(),
      interceptors: {
        request: { use: vi.fn(), eject: vi.fn() },
        response: { use: vi.fn(), eject: vi.fn() },
      },
    })),
  },
}));

// Import after mocking
import { api } from '../lib/api';

describe('API Client', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  describe('API Methods', () => {
    it('exposes documents API methods', () => {
      expect(api.documents).toBeDefined();
      expect(api.documents.list).toBeInstanceOf(Function);
      expect(api.documents.get).toBeInstanceOf(Function);
      expect(api.documents.upload).toBeInstanceOf(Function);
      expect(api.documents.process).toBeInstanceOf(Function);
      expect(api.documents.getStatus).toBeInstanceOf(Function);
      expect(api.documents.getExtraction).toBeInstanceOf(Function);
    });

    it('exposes extractions API methods', () => {
      expect(api.extractions).toBeDefined();
      expect(api.extractions.updateField).toBeInstanceOf(Function);
      expect(api.extractions.updateFieldsBatch).toBeInstanceOf(Function);
    });
  });
});
