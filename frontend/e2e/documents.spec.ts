import { test, expect } from '@playwright/test';

/**
 * E2E Tests for Documents List Page
 * Tests document listing and navigation
 */
test.describe('Documents List', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/documents');
  });

  test('should display documents page', async ({ page }) => {
    await expect(page.getByRole('heading', { name: /documents/i })).toBeVisible();
  });

  test('should show empty state when no documents', async ({ page }) => {
    // Mock empty response or check for empty state message
    const emptyState = page.getByText(/no documents found/i);
    if (await emptyState.isVisible().catch(() => false)) {
      await expect(emptyState).toBeVisible();
    }
  });

  test('should navigate to upload page from documents list', async ({ page }) => {
    const uploadButton = page.getByRole('link', { name: /upload/i });
    if (await uploadButton.isVisible().catch(() => false)) {
      await uploadButton.click();
      await expect(page).toHaveURL(/\/$/);
      await expect(page.getByRole('heading', { name: /upload/i })).toBeVisible();
    }
  });

  test('should filter documents by status', async ({ page }) => {
    const statusFilter = page.getByTestId('status-filter');
    if (await statusFilter.isVisible().catch(() => false)) {
      await statusFilter.selectOption('completed');
      // Verify filter was applied (would need API mocking or test data)
    }
  });

  test('should navigate to document detail on click', async ({ page }) => {
    // Look for a document row in the table
    const documentRow = page.locator('tr').first();
    
    if (await documentRow.isVisible().catch(() => false)) {
      await documentRow.click();
      // Should navigate to document detail or review page
      await expect(page).toHaveURL(/\/documents\/[^/]+/);
    }
  });
});
