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

// The search row turns into a column on a phone. Its flex-basis must not become the input's height, or the
// field fills half the screen and pushes the list out of view (both Aplikasi tabs share the same row).
test('375 px: kolom cari di Aplikasi tetap setinggi kolom isian', async ({ page }) => {
  await open(page, '/#/aplikasi')
  await expect(page.getByRole('heading', { name: 'Aplikasi', level: 1 })).toBeVisible({ timeout: 20_000 })

  await page.getByRole('tab', { name: 'Keahlian pegawai' }).click()
  const skills = page.getByRole('searchbox', { name: 'Cari keahlian' })
  await expect(skills).toBeVisible({ timeout: 20_000 })
  const skillBox = await skills.boundingBox()
  expect(skillBox?.height).toBeLessThanOrEqual(56)

  await page.getByRole('tab', { name: 'Aplikasi' }).click()
  const more = page.getByRole('button', { name: /Lihat semua aplikasi/ })
  await expect(more).toBeVisible({ timeout: 20_000 })
  await more.click()
  const apps = page.getByRole('searchbox', { name: 'Cari aplikasi' })
  await expect(apps).toBeVisible({ timeout: 20_000 })
  const appsBox = await apps.boundingBox()
  expect(appsBox?.height).toBeLessThanOrEqual(56)
})
