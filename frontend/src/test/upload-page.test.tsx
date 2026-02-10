import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { MemoryRouter, Routes, Route } from 'react-router-dom';
import UploadPage from '../pages/UploadPage';

// Mock the API
const mockUpload = vi.fn();
vi.mock('../lib/api', () => ({
  api: {
    documents: {
      upload: (...args: unknown[]) => mockUpload(...args),
    },
  },
}));

// Mock useNavigate
const mockNavigate = vi.fn();
vi.mock('react-router-dom', async () => {
  const actual = await vi.importActual('react-router-dom');
  return {
    ...actual,
    useNavigate: () => mockNavigate,
  };
});

describe('UploadPage', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  afterEach(() => {
    vi.resetAllMocks();
  });

  const renderUploadPage = () => {
    return render(
      <MemoryRouter>
        <Routes>
          <Route path="/" element={<UploadPage />} />
        </Routes>
      </MemoryRouter>
    );
  };

  describe('Rendering', () => {
    it('renders upload page with heading', () => {
      renderUploadPage();
      expect(screen.getByText('Upload Sales Contract')).toBeInTheDocument();
    });

    it('renders dropzone area', () => {
      renderUploadPage();
      expect(screen.getByTestId('dropzone')).toBeInTheDocument();
    });

    it('renders file input', () => {
      renderUploadPage();
      expect(screen.getByTestId('file-input')).toBeInTheDocument();
    });

    it('renders extraction info section', () => {
      renderUploadPage();
      expect(screen.getByText("What we'll extract:")).toBeInTheDocument();
      expect(screen.getByText('Buyer & seller information')).toBeInTheDocument();
      expect(screen.getByText('Property address & details')).toBeInTheDocument();
    });

    it('shows correct initial instructions', () => {
      renderUploadPage();
      expect(screen.getByText('Drag & drop a sales contract here, or click to select')).toBeInTheDocument();
      expect(screen.getByText('Supports PDF files up to 50MB')).toBeInTheDocument();
    });
  });

  describe('File Input', () => {
    it('dropzone has correct accessibility attributes', () => {
      renderUploadPage();
      const dropzone = screen.getByTestId('dropzone');
      expect(dropzone).toHaveAttribute('role', 'button');
      expect(dropzone).toHaveAttribute('aria-label', 'File upload dropzone');
    });

    it('file input accepts PDF files', () => {
      renderUploadPage();
      const fileInput = screen.getByTestId('file-input');
      expect(fileInput).toHaveAttribute('accept', 'application/pdf,.pdf');
    });
  });

  describe('File Upload Flow', () => {
    it('shows selected file info after selecting valid PDF', async () => {
      renderUploadPage();
      
      const fileInput = screen.getByTestId('file-input');
      const file = new File(['test content'], 'contract.pdf', { type: 'application/pdf' });
      
      fireEvent.change(fileInput, { target: { files: [file] } });

      await waitFor(() => {
        expect(screen.getByTestId('selected-file')).toHaveTextContent('contract.pdf');
      });
    });

    it('shows upload button after file selection', async () => {
      renderUploadPage();
      
      const fileInput = screen.getByTestId('file-input');
      const file = new File(['test content'], 'contract.pdf', { type: 'application/pdf' });
      
      fireEvent.change(fileInput, { target: { files: [file] } });

      await waitFor(() => {
        expect(screen.getByTestId('upload-button')).toBeInTheDocument();
      });
    });

    it('shows change file button after file selection', async () => {
      renderUploadPage();
      
      const fileInput = screen.getByTestId('file-input');
      const file = new File(['test content'], 'contract.pdf', { type: 'application/pdf' });
      
      fireEvent.change(fileInput, { target: { files: [file] } });

      await waitFor(() => {
        expect(screen.getByTestId('change-file-button')).toBeInTheDocument();
      });
    });

    it('calls API upload when upload button is clicked', async () => {
      mockUpload.mockResolvedValue({ data: { document_id: 'doc-123' } });
      
      renderUploadPage();
      
      const fileInput = screen.getByTestId('file-input');
      const file = new File(['test content'], 'contract.pdf', { type: 'application/pdf' });
      
      fireEvent.change(fileInput, { target: { files: [file] } });

      await waitFor(() => {
        expect(screen.getByTestId('upload-button')).toBeInTheDocument();
      });

      const uploadButton = screen.getByTestId('upload-button');
      fireEvent.click(uploadButton);

      await waitFor(() => {
        expect(mockUpload).toHaveBeenCalled();
      });
    });

    it('redirects to status page on successful upload', async () => {
      mockUpload.mockResolvedValue({ data: { document_id: 'doc-123' } });
      
      renderUploadPage();
      
      const fileInput = screen.getByTestId('file-input');
      const file = new File(['test content'], 'contract.pdf', { type: 'application/pdf' });
      
      fireEvent.change(fileInput, { target: { files: [file] } });

      await waitFor(() => {
        expect(screen.getByTestId('upload-button')).toBeInTheDocument();
      });

      const uploadButton = screen.getByTestId('upload-button');
      fireEvent.click(uploadButton);

      await waitFor(() => {
        expect(mockNavigate).toHaveBeenCalledWith('/documents/doc-123/status');
      });
    });

    it('shows progress indicator during upload', async () => {
      mockUpload.mockImplementation((_file: File, onProgress?: (progress: number) => void) => {
        // Simulate progress
        setTimeout(() => onProgress?.(50), 10);
        return new Promise((resolve) => {
          setTimeout(() => resolve({ data: { document_id: 'doc-123' } }), 100);
        });
      });
      
      renderUploadPage();
      
      const fileInput = screen.getByTestId('file-input');
      const file = new File(['test content'], 'contract.pdf', { type: 'application/pdf' });
      
      fireEvent.change(fileInput, { target: { files: [file] } });

      await waitFor(() => {
        expect(screen.getByTestId('upload-button')).toBeInTheDocument();
      });

      const uploadButton = screen.getByTestId('upload-button');
      fireEvent.click(uploadButton);

      await waitFor(() => {
        expect(screen.getByTestId('progress-indicator')).toBeInTheDocument();
        expect(screen.getByTestId('uploading-text')).toHaveTextContent('Uploading...');
      });
    });
  });

  describe('Error Handling', () => {
    it('shows error message on upload failure', async () => {
      mockUpload.mockRejectedValue(new Error('Upload failed'));
      
      renderUploadPage();
      
      const fileInput = screen.getByTestId('file-input');
      const file = new File(['test content'], 'contract.pdf', { type: 'application/pdf' });
      
      fireEvent.change(fileInput, { target: { files: [file] } });

      await waitFor(() => {
        expect(screen.getByTestId('upload-button')).toBeInTheDocument();
      });

      const uploadButton = screen.getByTestId('upload-button');
      fireEvent.click(uploadButton);

      await waitFor(() => {
        expect(screen.getByTestId('upload-error')).toBeInTheDocument();
        expect(screen.getByText('Failed to upload document. Please try again.')).toBeInTheDocument();
      });
    });

    it('shows specific error for 413 response', async () => {
      const error = { response: { status: 413 } };
      mockUpload.mockRejectedValue(error);
      
      renderUploadPage();
      
      const fileInput = screen.getByTestId('file-input');
      const file = new File(['test content'], 'contract.pdf', { type: 'application/pdf' });
      
      fireEvent.change(fileInput, { target: { files: [file] } });

      await waitFor(() => {
        expect(screen.getByTestId('upload-button')).toBeInTheDocument();
      });

      const uploadButton = screen.getByTestId('upload-button');
      fireEvent.click(uploadButton);

      await waitFor(() => {
        expect(screen.getByTestId('upload-error')).toBeInTheDocument();
        expect(screen.getByText('File too large. Maximum size is 50MB.')).toBeInTheDocument();
      });
    });

    it('shows retry button when error occurs', async () => {
      mockUpload.mockRejectedValue(new Error('Upload failed'));
      
      renderUploadPage();
      
      const fileInput = screen.getByTestId('file-input');
      const file = new File(['test content'], 'contract.pdf', { type: 'application/pdf' });
      
      fireEvent.change(fileInput, { target: { files: [file] } });

      await waitFor(() => {
        expect(screen.getByTestId('upload-button')).toBeInTheDocument();
      });

      const uploadButton = screen.getByTestId('upload-button');
      fireEvent.click(uploadButton);

      await waitFor(() => {
        expect(screen.getByTestId('retry-button')).toBeInTheDocument();
      });
    });

    it('clears error when retry is clicked', async () => {
      mockUpload.mockRejectedValue(new Error('Upload failed'));
      
      renderUploadPage();
      
      const fileInput = screen.getByTestId('file-input');
      const file = new File(['test content'], 'contract.pdf', { type: 'application/pdf' });
      
      fireEvent.change(fileInput, { target: { files: [file] } });

      await waitFor(() => {
        expect(screen.getByTestId('upload-button')).toBeInTheDocument();
      });

      fireEvent.click(screen.getByTestId('upload-button'));

      await waitFor(() => {
        expect(screen.getByTestId('retry-button')).toBeInTheDocument();
      });

      fireEvent.click(screen.getByTestId('retry-button'));

      await waitFor(() => {
        expect(screen.queryByTestId('upload-error')).not.toBeInTheDocument();
      });
    });
  });

  describe('File Validation', () => {
    it('rejects non-PDF files on selection', async () => {
      renderUploadPage();
      
      const fileInput = screen.getByTestId('file-input');
      const file = new File(['test content'], 'contract.jpg', { type: 'image/jpeg' });
      
      fireEvent.change(fileInput, { target: { files: [file] } });

      await waitFor(() => {
        expect(screen.getByTestId('upload-error')).toBeInTheDocument();
        expect(screen.getByText('Invalid file type. Please upload a PDF file.')).toBeInTheDocument();
      });
    });

    it('rejects oversized files on selection', async () => {
      renderUploadPage();
      
      const fileInput = screen.getByTestId('file-input');
      // Create a mock file that's over 50MB
      const largeContent = new Array(51 * 1024 * 1024).fill('a').join('');
      const file = new File([largeContent], 'large.pdf', { type: 'application/pdf' });
      Object.defineProperty(file, 'size', { value: 51 * 1024 * 1024 });
      
      fireEvent.change(fileInput, { target: { files: [file] } });

      await waitFor(() => {
        expect(screen.getByTestId('upload-error')).toBeInTheDocument();
        expect(screen.getByText(/File too large/)).toBeInTheDocument();
      });
    });

    it('shows retry button for validation errors', async () => {
      renderUploadPage();
      
      const fileInput = screen.getByTestId('file-input');
      const file = new File(['test content'], 'contract.jpg', { type: 'image/jpeg' });
      
      fireEvent.change(fileInput, { target: { files: [file] } });

      await waitFor(() => {
        expect(screen.getByTestId('retry-button')).toBeInTheDocument();
      });
    });
  });
});
