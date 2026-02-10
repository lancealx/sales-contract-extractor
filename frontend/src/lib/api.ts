import axios from 'axios';

const API_BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000';

const client = axios.create({
  baseURL: `${API_BASE_URL}/api`,
  headers: {
    'Content-Type': 'application/json',
  },
});

// Request/response interceptors for auth, logging, etc.
client.interceptors.request.use(
  (config) => {
    // Add auth token if needed
    return config;
  },
  (error) => Promise.reject(error)
);

client.interceptors.response.use(
  (response) => response,
  (error) => {
    console.error('API Error:', error);
    return Promise.reject(error);
  }
);

// Documents API
export const documents = {
  list: (page: number = 1, pageSize: number = 20, status?: string) =>
    client.get('/v1/documents', { params: { page, page_size: pageSize, status } }),
  
  get: (documentId: string) =>
    client.get(`/v1/documents/${documentId}`),
  
  upload: (file: File, onProgress?: (progress: number) => void) => {
    const formData = new FormData();
    formData.append('file', file);
    return client.post('/v1/documents', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
      onUploadProgress: onProgress ? (progressEvent) => {
        const progress = progressEvent.total
          ? Math.round((progressEvent.loaded * 100) / progressEvent.total)
          : 0;
        onProgress(progress);
      } : undefined,
    });
  },
  
  process: (documentId: string) =>
    client.post(`/v1/documents/${documentId}/process`),
  
  getStatus: (documentId: string) =>
    client.get(`/v1/documents/${documentId}/status`),
  
  getExtraction: (documentId: string) =>
    client.get(`/v1/documents/${documentId}/extraction`),
  
  // Export endpoints
  exportJson: (documentId: string) =>
    client.get(`/v1/documents/${documentId}/export/json`, { responseType: 'blob' }),
  
  exportCsv: (documentId: string) =>
    client.get(`/v1/documents/${documentId}/export/csv`, { responseType: 'blob' }),
};

// Extractions API
export const extractions = {
  updateField: (extractionId: string, fieldName: string, data: {
    value?: string;
    is_verified?: boolean;
    corrected_by?: string;
    notes?: string;
  }) =>
    client.patch(`/v1/extractions/${extractionId}/fields/${fieldName}`, {
      corrected_by: 'user', // Default user
      ...data,
    }),
  
  updateFieldsBatch: (extractionId: string, data: {
    corrected_by: string;
    fields: Array<{ field_name: string; value: string; notes?: string }>;
    is_verified?: boolean;
  }) =>
    client.patch(`/v1/extractions/${extractionId}/fields/batch`, data),
};

export const api = {
  documents,
  extractions,
};
