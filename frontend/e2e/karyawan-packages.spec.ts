// K8 happy path against the package fixtures: fill Profil Bisnis, hire CS-01, then read its built-in skills
// and its approval rules. `templates: 'packages'` makes the sample server answer /templates with the 20 real
// packages and keep the new employees in localStorage, so this runs before the BFF ships the endpoints.
import { expect, test } from '@playwright/test'
import { horizontalOverflow, open } from './helpers'

test('isi Profil Bisnis, buat pegawai CS-01, lihat keahlian bawaan dan persetujuan', async ({ page }) => {
  await open(page, '/#/mulai', { templates: 'packages', onboarding: 'off' })

  // 1. Profil Bisnis first, because no employee package can be made without it.
  await expect(page.getByRole('heading', { name: 'Kenali usaha Anda dulu' })).toBeVisible({ timeout: 20_000 })
  await page.getByLabel('Nama usaha').fill('Colorbox')
  await page.getByLabel('Bidang usaha').fill('Fashion')
  await page.getByLabel('Tentang usaha').fill('Toko kaos grafis untuk anak muda.')
  await page.getByLabel('Jam operasional').fill('Senin–Sabtu 09.00–20.00')
  await page.getByLabel('Kontak eskalasi').fill('0812-0000-0000')
  await page.getByRole('button', { name: 'Simpan dan lanjut' }).click()

  // 2. The catalog, with package roles ready.
  await expect(page.getByRole('heading', { name: 'Usaha Anda bergerak di bidang apa?' })).toBeVisible()
  await page.getByRole('button', { name: /Fashion dan pakaian/ }).click()
  await page.getByRole('button', { name: 'Lanjut' }).click()

  await expect(page.getByRole('heading', { name: 'Pegawai yang kami sarankan untuk Fashion dan pakaian' })).toBeVisible()
  const cs = page.getByRole('checkbox', { name: /^Layanan pelanggan/ })
  await expect(cs).toBeVisible()
  // The account already has Rian, Budi, and Siti, so keep their suggested names free; hire one package employee.
  for (const name of [/^Penulis naskah dan caption/, /^Perancang visual/, /^Penjawab pelanggan/]) {
    const box = page.getByRole('checkbox', { name })
    if (await box.isChecked()) await box.uncheck()
  }
  await cs.check()
  await page.getByLabel('Nama untuk Layanan pelanggan').fill('Rina')

  const create = page.getByRole('button', { name: /^Buat \d+ pegawai$/ })
  await create.click()

  // 3. Finished; open the new package employee.
  await expect(page.getByRole('heading', { name: 'Tim Anda siap' })).toBeVisible({ timeout: 40_000 })
  const rina = page.locator('li.start-done', { hasText: 'Rina' })
  await expect(rina).toBeVisible()
  await rina.getByRole('link', { name: 'Lihat' }).click()

  // 4. Ringkasan: the package's approvals and human-only work, in plain language.
  await expect(page.getByRole('heading', { name: /Ketentuan dari paket Layanan pelanggan/ })).toBeVisible()
  await expect(page.getByRole('heading', { name: 'Perlu persetujuan Anda' })).toBeVisible()
  await expect(page.getByText(/Mengirim jawaban dengan informasi yang belum ada di info usaha/)).toBeVisible()
  await expect(page.getByRole('heading', { name: 'Hanya dikerjakan manusia' })).toBeVisible()
  await expect(page.getByText('Mengirim atau mengembalikan uang')).toBeVisible()

  // 5. Keahlian: package skills are read-only and separate from the owner's own instructions. The row leads with
  // the plain title and short plain description, never the raw SKILL.md prose.
  await page.getByRole('tab', { name: 'Keahlian' }).click()
  await expect(page.getByRole('heading', { name: 'Keahlian bawaan' })).toBeVisible()
  await expect(page.getByText('Jawab pertanyaan pelanggan').first()).toBeVisible()
  await expect(page.getByText('Menjawab pertanyaan pelanggan hanya dari info usaha yang tersedia.')).toBeVisible()
  await expect(page.getByText('Tidak bisa diubah').first()).toBeVisible()
  await expect(page.getByRole('heading', { name: 'Cara kerja khusus' })).toBeVisible()

  // 6. No horizontal scroll at phone width either.
  await page.setViewportSize({ width: 375, height: 812 })
  expect(await horizontalOverflow(page)).toBeLessThanOrEqual(1)
})
