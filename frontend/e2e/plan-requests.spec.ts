import { expect, test } from '@playwright/test'
import { open } from './helpers'

// Paket & pemakaian no longer switches a plan from a dialog: an owner asks, the platform team answers in
// Alat admin. These tests are read-only; they never create a request against the shared workspace.
test('Paket menampilkan tiga paket, paket aktif, dan cara mengajukan', async ({ page }) => {
  await open(page, '/#/pengaturan/paket')

  await expect(page.getByRole('heading', { name: 'Paket & pemakaian', level: 2 })).toBeVisible({ timeout: 20_000 })
  await expect(page.locator('.plan-grid .plan')).toHaveCount(3)
  await expect(page.locator('.plan[data-current] h3')).toHaveText('Bisnis')
  await expect(page.getByRole('button', { name: 'Ajukan paket ini' })).toHaveCount(2)
  // The old demo dialog and its "Coba paket ini" are gone.
  await expect(page.getByText('mode demo', { exact: false })).toHaveCount(0)
  await expect(page.getByRole('button', { name: 'Coba paket ini' })).toHaveCount(0)
})

test('Alat admin menampilkan bagian Permintaan paket untuk tim Pegawai AI', async ({ page }) => {
  await open(page, '/#/alat-admin')

  await expect(page.getByRole('link', { name: /Permintaan paket/ })).toBeVisible({ timeout: 20_000 })
})
