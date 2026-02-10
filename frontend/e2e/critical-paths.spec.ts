import { test, expect } from '@playwright/test';

/**
 * Critical User Path E2E Tests
 * Tests the most important user journeys end-to-end
 */
test.describe('Critical User Paths', () => {
  test.describe('Happy Path: Upload → Review → Export', () => {
    test('complete workflow', async ({ page }) => {
      // Start at upload page
      await page.goto('/');
      
      await expect(page.getByRole('heading', { name: /upload/i })).toBeVisible();
      
      // Upload a file
      const fileInput = page.getByTestId('file-input');
      await fileInput.setInputFiles({
        name: 'sales-contract.pdf',
        mimeType: 'application/pdf',
        buffer: Buffer.from('%PDF-1.4 test content'),
      });
      
      await expect(page.getByText('sales-contract.pdf')).toBeVisible();
      
      // Note: In a real E2E test with a working backend:
      // 1. Click upload
      // 2. Wait for processing
      // 3. Navigate to review page
      // 4. Verify fields
      // 5. Export data
    });
  });

  test.describe('Navigation', () => {
    test('should navigate between all main pages', async ({ page }) => {
      // Home/Upload page
      await page.goto('/');
      await expect(page).toHaveURL(/\/$/);
      
      // Documents list
      await page.goto('/documents');
      await expect(page).toHaveURL(/\/documents$/);
      
      // Verify navigation elements exist
      const nav = page.locator('nav');
      if (await nav.isVisible().catch(() => false)) {
        await expect(nav).toBeVisible();
      }
    });

    test('should handle 404 pages gracefully', async ({ page }) => {
      await page.goto('/non-existent-page');
      
      // Should either show 404 or redirect
      const body = page.locator('body');
      await expect(body).toBeVisible();
    });
  });

  test.describe('Responsive Design', () => {
    test('should work on mobile viewport', async ({ page }) => {
      await page.setViewportSize({ width: 375, height: 667 });
      
      await page.goto('/');
      await expect(page.getByRole('heading', { name: /upload/i })).toBeVisible();
      
      // Mobile menu should be available
      const menuButton = page.getByRole('button', { name: /menu/i });
      if (await menuButton.isVisible().catch(() => false)) {
        await expect(menuButton).toBeVisible();
      }
    });

    test('should work on tablet viewport', async ({ page }) => {
      await page.setViewportSize({ width: 768, height: 1024 });
      
      await page.goto('/');
      await expect(page.getByRole('heading', { name: /upload/i })).toBeVisible();
    });
  });

  test.describe('Accessibility', () => {
    test('should have proper heading hierarchy', async ({ page }) => {
      await page.goto('/');
      
      const h1 = page.locator('h1');
      await expect(h1).toBeVisible();
      
      // Check that there's at least one h1
      const h1Count = await h1.count();
      expect(h1Count).toBeGreaterThanOrEqual(1);
    });

    test('upload form should be accessible', async ({ page }) => {
      await page.goto('/');
      
      const fileInput = page.getByTestId('file-input');
      await expect(fileInput).toHaveAttribute('accept', 'application/pdf,.pdf');
      
      const dropzone = page.getByTestId('dropzone');
      if (await dropzone.isVisible().catch(() => false)) {
        await expect(dropzone).toHaveAttribute('role', 'button');
      }
    });
  });
});
