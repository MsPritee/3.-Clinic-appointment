import { expect, test } from '@playwright/test'

test.describe('smoke', () => {
  test('home page renders clinic directory', async ({ page }) => {
    await page.goto('/', { waitUntil: 'domcontentloaded' })
    await expect(page).toHaveTitle(/ClinicFlow/i)
    await expect(page.getByRole('heading', { name: /Find care nearby/i })).toBeVisible()
  })

  test('login page renders form', async ({ page }) => {
    await page.goto('/login')
    await expect(page.getByRole('button', { name: /sign in|login/i })).toBeVisible()
  })

  test('unknown route shows not found', async ({ page }) => {
    await page.goto('/this-route-does-not-exist')
    await expect(page.getByText(/not found|404/i)).toBeVisible()
  })
})