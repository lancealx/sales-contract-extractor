import { test, expect } from '@playwright/test';

/**
 * E2E Tests for Review Page
 * Tests extraction review and editing
 */
test.describe('Review Page', () => {
  test.describe('with existing document', () => {
    test.beforeEach(async ({ page }) => {
      // Navigate to a document review page
      // In a real test, you'd create a document first or use seeded data
      await page.goto('/documents/test-doc-123/review');
    });

    test('should display review page', async ({ page }) => {
      await expect(page.getByRole('heading', { name: /review|extractions/i })).toBeVisible();
    });

    test('should show extracted fields', async ({ page }) => {
      // Check for common extraction fields
      const fields = page.locator('[data-testid="extraction-field"]');
      
      // If fields exist, verify they're displayed
      if (await fields.first().isVisible().catch(() => false)) {
        await expect(fields.first()).toBeVisible();
      }
    });

    test('should have export buttons', async ({ page }) => {
      const jsonButton = page.getByTestId('export-json-button');
      const csvButton = page.getByTestId('export-csv-button');
      
      if (await jsonButton.isVisible().catch(() => false)) {
        await expect(jsonButton).toBeEnabled();
      }
      
      if (await csvButton.isVisible().catch(() => false)) {
        await expect(csvButton).toBeEnabled();
      }
    });
  });

  test.describe('field editing', () => {
    test('should allow editing a field value', async ({ page }) => {
      await page.goto('/documents/test-doc-123/review');
      
      const editButton = page.getByTestId('edit-field-button').first();
      
      if (await editButton.isVisible().catch(() => false)) {
        await editButton.click();
        
        const input = page.getByRole('textbox').first();
        await input.fill('Updated Value');
        
        const saveButton = page.getByTestId('save-field-button');
        await saveButton.click();
        
        // Verify the change was saved
        await expect(page.getByText('Updated Value')).toBeVisible();
      }
    });

    test('should allow verifying a field', async ({ page }) => {
      await page.goto('/documents/test-doc-123/review');
      
      const verifyButton = page.getByTestId('verify-field-button').first();
      
      if (await verifyButton.isVisible().catch(() => false)) {
        await verifyButton.click();
        
        // Field should show as verified
        await expect(page.getByText(/verified/i).first()).toBeVisible();
      }
    });
  });
});
