import { expect, test } from '@playwright/test'
import { open } from './helpers'

test('Pelanggan: Ambil alih lalu Kembalikan ke pegawai (mock handover=queue)', async ({ page }) => {
  await open(page, '/#/pelanggan/mock-conv-1', { handover: 'queue', whatsapp: 'ready' })

  await expect(page.getByRole('heading', { name: 'Dewi Lestari' })).toBeVisible({ timeout: 20_000 })
  await expect(page.getByText('Pelanggan ini meminta bantuan manusia.')).toBeVisible()

  await page.getByRole('button', { name: 'Ambil alih', exact: true }).click()
  await expect(page.getByText('Diambil alih oleh Anda.')).toBeVisible({ timeout: 20_000 })
  await expect(page.getByRole('button', { name: 'Kembalikan ke pegawai' })).toBeVisible()

  await page.getByRole('button', { name: 'Kembalikan ke pegawai' }).click()
  await expect(page.getByText('Siti akan mulai membalas pelanggan ini lagi. Lanjut?')).toBeVisible()
  await page.getByRole('button', { name: 'Kembalikan', exact: true }).click()

  await expect(page.getByText('Dijawab oleh Siti.')).toBeVisible({ timeout: 20_000 })
  await expect(page.getByText('Pelanggan ini meminta bantuan manusia.')).toHaveCount(0)
  await expect(page.getByRole('button', { name: 'Ambil alih', exact: true })).toBeVisible()
})
