import { describe, it, expect } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import { MemoryRouter, Routes, Route } from 'react-router-dom';
import Layout from '../components/Layout';

// Mock components for testing
const HomePage = () => <div>Home Page</div>;
const UploadPage = () => <div>Upload Page</div>;
const DocumentsPage = () => <div>Documents Page</div>;

describe('Layout Component', () => {
  it('renders header with logo and navigation', () => {
    render(
      <MemoryRouter>
        <Layout>
          <div>Test Content</div>
        </Layout>
      </MemoryRouter>
    );

    // Check header elements
    expect(screen.getByText('Sales Contract Extractor')).toBeInTheDocument();
    expect(screen.getByText('Upload')).toBeInTheDocument();
    expect(screen.getByText('Documents')).toBeInTheDocument();
  });

  it('renders children content', () => {
    render(
      <MemoryRouter>
        <Layout>
          <div>Test Content</div>
        </Layout>
      </MemoryRouter>
    );

    expect(screen.getByText('Test Content')).toBeInTheDocument();
  });

  it('renders footer', () => {
    render(
      <MemoryRouter>
        <Layout>
          <div>Test Content</div>
        </Layout>
      </MemoryRouter>
    );

    // Look for footer text (copyright symbol in footer)
    expect(screen.getByText(/© \d{4}/)).toBeInTheDocument(); // Year
  });

  it('navigation links point to correct routes', () => {
    render(
      <MemoryRouter initialEntries={['/']}>
        <Layout>
          <div>Test Content</div>
        </Layout>
      </MemoryRouter>
    );

    const uploadLink = screen.getByText('Upload').closest('a');
    const documentsLink = screen.getByText('Documents').closest('a');

    expect(uploadLink).toHaveAttribute('href', '/');
    expect(documentsLink).toHaveAttribute('href', '/documents');
  });

  it('highlights active navigation item', () => {
    render(
      <MemoryRouter initialEntries={['/documents']}>
        <Layout>
          <div>Test Content</div>
        </Layout>
      </MemoryRouter>
    );

    // The Documents link should have active styling (bg-blue-700)
    const documentsLink = screen.getByText('Documents').closest('a');
    expect(documentsLink).toHaveClass('bg-blue-700');
  });

  it('logo links to home page', () => {
    render(
      <MemoryRouter>
        <Layout>
          <div>Test Content</div>
        </Layout>
      </MemoryRouter>
    );

    const logoLink = screen.getByText('Sales Contract Extractor').closest('a');
    expect(logoLink).toHaveAttribute('href', '/');
  });
});

describe('Routing', () => {
  it('renders UploadPage on / route', () => {
    render(
      <MemoryRouter initialEntries={['/']}>
        <Routes>
          <Route path="/" element={<Layout><HomePage /></Layout>} />
        </Routes>
      </MemoryRouter>
    );

    expect(screen.getByText('Home Page')).toBeInTheDocument();
  });

  it('renders UploadPage on /upload route', () => {
    render(
      <MemoryRouter initialEntries={['/upload']}>
        <Routes>
          <Route path="/upload" element={<Layout><UploadPage /></Layout>} />
        </Routes>
      </MemoryRouter>
    );

    expect(screen.getByText('Upload Page')).toBeInTheDocument();
  });

  it('renders DocumentsPage on /documents route', () => {
    render(
      <MemoryRouter initialEntries={['/documents']}>
        <Routes>
          <Route path="/documents" element={<Layout><DocumentsPage /></Layout>} />
        </Routes>
      </MemoryRouter>
    );

    expect(screen.getByText('Documents Page')).toBeInTheDocument();
  });

  it('navigation works between routes', () => {
    render(
      <MemoryRouter initialEntries={['/']}>
        <Layout>
          <Routes>
            <Route path="/" element={<HomePage />} />
            <Route path="/documents" element={<DocumentsPage />} />
          </Routes>
        </Layout>
      </MemoryRouter>
    );

    // Start on home page
    expect(screen.getByText('Home Page')).toBeInTheDocument();

    // Click on Documents link
    fireEvent.click(screen.getByText('Documents'));

    // Should be on documents page
    expect(screen.getByText('Documents Page')).toBeInTheDocument();
  });
});
