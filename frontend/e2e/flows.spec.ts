import { expect, test } from '@playwright/test'

test.describe('login flow', () => {
  test('shows validation errors on empty submit', async ({ page }) => {
    await page.goto('/login', { waitUntil: 'domcontentloaded' })
    await page.getByRole('button', { name: /sign in|login/i }).click()
    await expect(page.getByText(/enter a valid email address|enter your password|required/i).first()).toBeVisible()
  })

  test('links to password recovery', async ({ page }) => {
    await page.goto('/login', { waitUntil: 'domcontentloaded' })
    await page.getByRole('link', { name: /forgot password/i }).click()
    await expect(page).toHaveURL(/forgot-password/)
  })
})

test.describe('public booking flow', () => {
  test('booking page renders clinic shell without auth', async ({ page }) => {
    await page.goto('/c/sunrise', { waitUntil: 'domcontentloaded' })
    await expect(page.locator('body')).not.toBeEmpty()
    // Public booking must not redirect to login.
    await expect(page).not.toHaveURL(/login/)
  })
})

test.describe('protected operational flows', () => {
  for (const [name, path] of [
    ['queue', '/app/queue'],
    ['billing', '/app/billing'],
  ] as const) {
    test(`${name} requires authentication`, async ({ page }) => {
      await page.goto(path, { waitUntil: 'domcontentloaded' })
      await expect(page).toHaveURL(/login/)
    })
  }
})