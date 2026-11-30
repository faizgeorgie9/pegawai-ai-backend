import { expect, test } from '@playwright/test'
import { horizontalOverflow, open } from './helpers'

test.use({ viewport: { width: 375, height: 812 } })

test('375 px: Beranda dan Chat tidak menggulir mendatar', async ({ page }) => {
  await open(page, '/')
  await expect(page.getByRole('heading', { name: 'Beranda', level: 1 })).toBeVisible({ timeout: 20_000 })
  await expect(page.getByRole('heading', { name: 'Perlu persetujuan Anda' })).toBeVisible()
  expect(await horizontalOverflow(page)).toBeLessThanOrEqual(1)

  await page.goto('/#/chat/siti')
  await expect(page.locator('#msg')).toBeVisible({ timeout: 20_000 })
  await expect(page.getByRole('heading', { name: 'Siti', level: 1 })).toBeVisible()
  expect(await horizontalOverflow(page)).toBeLessThanOrEqual(1)
})
