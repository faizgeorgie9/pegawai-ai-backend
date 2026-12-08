import { expect, test } from '@playwright/test'
import { open } from './helpers'

test.describe('alur utama', () => {
  // Tes ini sengaja tanpa storage state: formulir masuk sungguhan harus terlihat dan berhasil.
  test.use({ storageState: { cookies: [], origins: [] } })

  test('masuk lewat formulir lalu sampai di Beranda', async ({ page }) => {
    await page.goto('/')

    await expect(page.getByRole('heading', { name: 'Pegawai AI', level: 1 })).toBeVisible()
    await page.locator('#login-email').fill('admin@pegawai.ai')
    await page.locator('#login-password').fill('Admin1234!')
    await page.locator('.login-submit').click()

    await expect(page.getByRole('heading', { name: 'Beranda', level: 1 })).toBeVisible({ timeout: 20_000 })
    await expect(page.getByText('Yang perlu Anda kerjakan hari ini.')).toBeVisible()
  })
})

test('chat /demo semua menampilkan gambar, video, suara, tabel, dan dokumen; pratinjau terbuka lalu tertutup', async ({ page }) => {
  await open(page, '/#/obrolan/pegawai/siti')

  const composer = page.locator('#msg')
  await expect(composer).toBeVisible({ timeout: 20_000 })
  await composer.fill('/demo semua')
  await composer.press('Enter')

  await expect(page.getByText('Semua contoh hasil sudah siap', { exact: false })).toBeVisible({ timeout: 20_000 })

  // Satu kartu untuk tiap jenis berkas.
  await expect(page.getByRole('button', { name: 'Perbesar gambar: gambar-carousel-1.png' })).toBeVisible()
  await expect(page.getByRole('button', { name: 'Putar video: video-produk.webm' })).toBeVisible()
  await expect(page.getByText('sapaan-suara.wav')).toBeVisible()
  await expect(page.getByText('stok-november.csv')).toBeVisible()
  await expect(page.getByText('katalog-produk.pdf')).toBeVisible()

  // Pratinjau gambar: satu klik membuka, satu Escape menutup.
  await page.getByRole('button', { name: 'Perbesar gambar: gambar-carousel-1.png' }).click()
  const lightbox = page.locator('dialog.lb')
  await expect(lightbox).toBeVisible()
  await expect(lightbox.locator('img.lb-img')).toBeVisible()
  await page.keyboard.press('Escape')
  await expect(lightbox).toBeHidden()
  await expect(page.getByRole('button', { name: 'Perbesar gambar: gambar-carousel-1.png' })).toBeVisible()
})

test('kartu persetujuan Instagram: Setujui lalu Terbit (mock)', async ({ page }) => {
  await open(page, '/#/obrolan/pegawai/siti', { approval: 'pending', publish: 'ok' })

  const composer = page.locator('#msg')
  await expect(composer).toBeVisible({ timeout: 20_000 })
  await composer.fill('/demo posting')
  await composer.press('Enter')

  await expect(page.getByText('Draf postingan siap', { exact: false })).toBeVisible({ timeout: 20_000 })
  await expect(page.getByRole('button', { name: 'Perbesar gambar: gambar-carousel-1.png' })).toBeVisible()
  await expect(page).toHaveURL(/\/#\/obrolan\/pegawai\/siti\/mock-sess-\d+/)

  // Muat ulang sesi: daftar persetujuan dibaca lagi dan kartu muncul di chat yang sama.
  await page.reload()
  const card = page.getByRole('group', { name: 'Persetujuan posting Instagram' })
  await expect(card).toBeVisible({ timeout: 20_000 })
  await expect(card).toContainText('Posting ke Instagram @colorbox.id')

  await card.getByRole('button', { name: 'Setujui' }).click()
  await expect(card).toContainText('Terbit di Instagram.', { timeout: 20_000 })
  await expect(card.getByText('Terbit.')).toBeVisible()
})
