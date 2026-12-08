import { expect, test } from '@playwright/test'

// Uji sambungan ke BFF NYATA (bukan mock): `npm run e2e:real` menyalakan `npm run dev` di port 5211
// dan memakai BFF + Postgres seperti deploy. Tidak ada `__mock`; layar membaca endpoint sungguhan.
// Tujuannya menangkap ketidakcocokan kontrak (field hilang, nama kunci beda) yang tidak terlihat di mock.
const GATE = '/bff/api/features'

test('gerbang: satu jawaban /features, menu tampil, dan tidak ada probe susulan', async ({ page }) => {
  const probes: string[] = []
  const gates: string[] = []
  page.on('request', (r) => {
    const u = new URL(r.url())
    if (u.pathname === GATE) gates.push(u.pathname)
    // Probe hanya dipakai bila /features tidak menjawab 2xx (features.ts). Search persis membedakannya
    // dari permintaan layar yang sama dengan limit lain.
    if (u.pathname === '/bff/api/artifacts' && u.search === '?limit=1') probes.push(u.pathname + u.search)
    if (u.pathname === '/bff/api/social/posts' && u.search.includes('limit=1')) probes.push(u.pathname + u.search)
  })

  await page.goto('/')
  await expect(page.locator('a[href="#/output"]')).toBeVisible({ timeout: 25_000 })
  await expect(page.locator('a[href="#/pelanggan"]')).toBeVisible()

  const cached = await page.evaluate(() => sessionStorage.getItem('pa.features'))
  const gate = JSON.parse(cached ?? '{}') as { full?: boolean; state?: Record<string, boolean> }
  expect(gate.full).toBe(true)
  for (const key of ['output', 'pelanggan', 'aiAccounts', 'telegram', 'skillFiles', 'social']) {
    expect(gate.state?.[key]).toBe(true)
  }
  expect(gates.length).toBeLessThanOrEqual(1)
  expect(probes).toEqual([])

  const token = await page.evaluate(() => localStorage.getItem('pegawai_ai_token'))
  const res = await page.request.get(GATE, { headers: { Authorization: `Bearer ${token}` } })
  expect(res.status()).toBe(200)
  expect(res.headers()['cache-control']).toBe('private, max-age=300')
})

test('Output: daftar nyata, filter jenis, dan keadaan kosong/jujur', async ({ page }) => {
  await page.goto('/#/output')
  await expect(page.getByRole('heading', { name: 'Hasil kerja', exact: true })).toBeVisible({ timeout: 25_000 })
  // Ruang kerja baru boleh kosong: "0 hasil" atau ajakan "Belum ada hasil" sama-sama sah.
  await expect(page.getByText(/^\d+ hasil$/).or(page.getByRole('heading', { name: 'Belum ada hasil' })).first()).toBeVisible()
  for (const chip of ['Semua', 'Gambar', 'Video', 'Suara', 'Dokumen', 'Tabel']) {
    await expect(page.getByRole('button', { name: new RegExp(`^${chip}`) }).first()).toBeVisible()
  }
  // Entah ada tile atau keadaan kosong yang jelas; tidak boleh ErrorLine.
  const empty = await page.getByText('Belum ada hasil').count()
  const tiles = await page.getByRole('button', { name: 'Lihat' }).count()
  expect(empty + tiles).toBeGreaterThan(0)
  await expect(page.getByText('Hasil belum bisa dimuat.')).toHaveCount(0)
})

test('Pelanggan: antrean dan tab memakai endpoint nyata', async ({ page }) => {
  await page.goto('/#/pelanggan')
  await expect(page.getByRole('heading', { name: 'Pelanggan', exact: true })).toBeVisible({ timeout: 25_000 })
  await expect(page.getByRole('button', { name: /^Perlu manusia/ })).toBeVisible()
  await expect(page.getByRole('button', { name: /^Ditangani staf/ })).toBeVisible()
  await expect(page.getByRole('button', { name: /^Semua/ })).toBeVisible()
  await expect(page.getByText('Percakapan belum bisa dimuat.')).toHaveCount(0)
})

test('Kunci layanan AI: daftar penyedia nyata dan bagian yang belum tersedia', async ({ page }) => {
  await page.goto('/#/pengaturan/akun-ai')
  await expect(page.getByRole('heading', { name: 'Kunci layanan AI', exact: true }).first()).toBeVisible({ timeout: 25_000 })
  await expect(page.getByRole('button', { name: 'Sambungkan OpenRouter' })).toBeVisible()
  await expect(page.getByRole('button', { name: 'Tambah kunci' }).first()).toBeVisible()
  // claude-subscription dikirim available:false; layar menampilkannya sebagai "Belum tersedia", bukan baris kunci.
  await expect(page.getByRole('heading', { name: 'Belum tersedia' })).toBeVisible()
  await expect(page.getByText('Kunci layanan AI belum bisa dimuat. Coba lagi sebentar.')).toHaveCount(0)
})

test('Telegram: status pegawai nyata dimuat tanpa galat', async ({ page }) => {
  await page.goto('/#/agen/siti?tab=telegram')
  const card = page.locator('.cbox.tg')
  await expect(card).toBeVisible({ timeout: 25_000 })
  await expect(card.locator('h2')).toHaveText(/^(Hubungkan )?Telegram$/)
  await expect(page.getByText('Status Telegram belum bisa dimuat. Coba lagi sebentar.')).toHaveCount(0)
})

test('Cara kerja khusus: bagian tampil walau daftar keahlian Hermes gagal', async ({ page }) => {
  await page.goto('/#/agen/siti?tab=keahlian')
  // Hermes boleh mati di mesin lokal: switch keahlian akan menampilkan galat, tetapi bagian milik BFF
  // (cara kerja khusus) harus tetap tampil karena endpoint-nya terpisah.
  await expect(page.locator('#cs-h')).toHaveText('Cara kerja khusus', { timeout: 30_000 })
  await expect(page.getByRole('button', { name: 'Tambah cara kerja' })).toBeVisible()
  await expect(page.getByText('Fitur ini belum tersedia.')).toHaveCount(0)
})

test('Aplikasi: empat kartu platform sosial nyata tampil', async ({ page }) => {
  await page.goto('/#/aplikasi')
  for (const id of ['instagram', 'canva', 'youtube', 'tiktok']) {
    const card = page.locator(`.app-card[data-app="${id}"]`)
    await expect(card).toBeVisible({ timeout: 30_000 })
  }
  await expect(page.locator('.app-card[data-app="youtube"]')).toContainText('YouTube')
  await expect(page.locator('.app-card[data-app="tiktok"]')).toContainText('TikTok')
  // Dengan social menyala, kartu tidak boleh jatuh ke mode "Segera hadir" tanpa tombol.
  const tiktokStatus = await page.locator('.app-card[data-app="tiktok"]').getAttribute('data-s')
  expect(tiktokStatus).not.toBeNull()
})

test.describe('375 px', () => {
  test.use({ viewport: { width: 375, height: 812 } })

  for (const [name, path, ready] of [
    ['Hasil kerja', '/#/output', /^Hasil kerja$/],
    ['Pelanggan', '/#/pelanggan', /^Pelanggan$/],
    ['Kunci layanan AI', '/#/pengaturan/akun-ai', /^Kunci layanan AI$/],
  ] as const) {
    test(`${name} tidak menggulir mendatar`, async ({ page }) => {
      await page.goto(path)
      await expect(page.getByRole('heading', { name: ready }).first()).toBeVisible({ timeout: 25_000 })
      const extra = await page.evaluate(
        () => Math.max(document.documentElement.scrollWidth, document.body.scrollWidth) - window.innerWidth,
      )
      expect(extra).toBeLessThanOrEqual(1)
    })
  }
})
