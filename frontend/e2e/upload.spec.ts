import { test, expect } from '@playwright/test';

/**
 * E2E Tests for Upload Page
 * Tests the critical user path: file upload
 */
test.describe('Upload Page', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/');
  });

  test('should display upload page with correct heading', async ({ page }) => {
    await expect(page.getByRole('heading', { name: /upload sales contract/i })).toBeVisible();
    await expect(page.getByText(/drag & drop/i)).toBeVisible();
  });

  test('should show file info after selecting valid PDF', async ({ page }) => {
    // Create a test PDF file
    const fileInput = page.getByTestId('file-input');
    
    // Create a buffer representing a minimal PDF
    const pdfBuffer = Buffer.from('%PDF-1.4\n1 0 obj\n<<\n/Type /Catalog\n>>\nendobj\nxref\ntrailer\n<<\n/Root 1 0 R\n>>\n%%EOF');
    
    await fileInput.setInputFiles({
      name: 'test-contract.pdf',
      mimeType: 'application/pdf',
      buffer: pdfBuffer,
    });

    await expect(page.getByText('test-contract.pdf')).toBeVisible();
    await expect(page.getByTestId('upload-button')).toBeVisible();
  });

  test('should validate file type', async ({ page }) => {
    const fileInput = page.getByTestId('file-input');
    
    await fileInput.setInputFiles({
      name: 'test-image.jpg',
      mimeType: 'image/jpeg',
      buffer: Buffer.from('fake image data'),
    });

    await expect(page.getByText(/invalid file type/i)).toBeVisible();
  });

  test('should allow changing selected file', async ({ page }) => {
    const fileInput = page.getByTestId('file-input');
    
    await fileInput.setInputFiles({
      name: 'first.pdf',
      mimeType: 'application/pdf',
      buffer: Buffer.from('%PDF-1.4'),
    });

    await expect(page.getByText('first.pdf')).toBeVisible();

    await fileInput.setInputFiles({
      name: 'second.pdf',
      mimeType: 'application/pdf',
      buffer: Buffer.from('%PDF-1.4'),
    });

    await expect(page.getByText('second.pdf')).toBeVisible();
    await expect(page.getByText('first.pdf')).not.toBeVisible();
  });
});
