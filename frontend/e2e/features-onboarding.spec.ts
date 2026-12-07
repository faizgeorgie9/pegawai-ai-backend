import { expect, test } from '@playwright/test'
import { open } from './helpers'

test('gerbang fitur: tautan dalam ke Output saat features=off menampilkan pesan belum tersedia', async ({ page }) => {
  await open(page, '/#/output', { features: 'off' })

  await expect(page.getByRole('heading', { name: 'Fitur ini belum tersedia.' })).toBeVisible({ timeout: 20_000 })
  await expect(page.getByText('Fitur ini belum bisa dipakai di ruang kerja Anda.')).toBeVisible()
  await expect(page.getByRole('link', { name: 'Kembali ke Beranda' })).toBeVisible()
  // Halaman Hasil kerja yang sebenarnya tidak boleh ikut dirender.
  await expect(page.getByRole('heading', { name: 'Hasil kerja' })).toHaveCount(0)
})

test('onboarding fresh: pilih jenis usaha, buat pegawai, lalu "Tim Anda siap"', async ({ page }) => {
  await open(page, '/#/mulai', { onboarding: 'fresh' })

  // K8: onboarding starts with Profil Bisnis, read by every package employee.
  await expect(page.getByRole('heading', { name: 'Kenali usaha Anda dulu' })).toBeVisible({ timeout: 20_000 })
  await page.getByLabel('Nama usaha').fill('Colorbox')
  await page.getByLabel('Bidang usaha').fill('Fashion')
  await page.getByLabel('Tentang usaha').fill('Toko kaos grafis.')
  await page.getByLabel('Jam operasional').fill('Senin–Sabtu 09.00–20.00')
  await page.getByLabel('Kontak eskalasi').fill('0812-0000-0000')
  await page.getByRole('button', { name: 'Simpan dan lanjut' }).click()

  await expect(page.getByRole('heading', { name: 'Usaha Anda bergerak di bidang apa?' })).toBeVisible({ timeout: 20_000 })
  await page.getByRole('button', { name: /Fashion dan pakaian/ }).click()
  await page.getByRole('button', { name: 'Lanjut' }).click()

  await expect(page.getByRole('heading', { name: 'Pegawai yang kami sarankan untuk Fashion dan pakaian' })).toBeVisible()
  const create = page.getByRole('button', { name: /^Buat \d+ pegawai$/ })
  await expect(create).toBeVisible({ timeout: 20_000 })
  await create.click()

  await expect(page.getByRole('heading', { name: 'Tim Anda siap' })).toBeVisible({ timeout: 40_000 })
  await expect(page.getByText('pegawai sudah bekerja untuk Fashion dan pakaian.')).toBeVisible()
})
