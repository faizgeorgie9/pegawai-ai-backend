import { expect, test } from '@playwright/test'
import { open } from './helpers'

// Escape bersarang: panel tugas (dialog 1) membuka pratinjau gambar (dialog 2). Satu Escape hanya
// boleh menutup pratinjau; panel tugas dan catatan yang belum dikirim harus tetap ada.
// Ini perilaku Chromium yang tidak bisa diuji di jsdom, jadi data papan dipalsukan di jaringan
// supaya tes tidak bergantung pada tugas yang kebetulan ada di basis data pengembang.
const ID = '11111111-1111-4111-8111-111111111111'
const NOTE = 'Catatan penting yang belum dikirim'

const card = {
  id: ID,
  title: 'Buat poster promo',
  column: 'done',
  status: 'done',
  kind: 'task',
  priority: 0,
  assignee: { bot: 'budi', name: 'Budi', color: 'indigo' },
  parent: null,
  scheduled_at: 0,
  block_kind: '',
  outcome: 'ok',
  line: 'Selesai. Poster siap ditinjau.',
  cost: null,
  estimated: false,
  link: '',
  children_done: 0,
  children_total: 0,
  primary_action: null,
  more_actions: [],
}

const board = {
  columns: [
    { id: 'queue', label: 'Antre', hint: '', total: 0, cards: [] },
    { id: 'running', label: 'Dikerjakan', hint: '', total: 0, cards: [] },
    { id: 'needs_you', label: 'Perlu Anda', hint: '', total: 0, cards: [] },
    { id: 'done', label: 'Selesai', hint: '', total: 1, cards: [card] },
    { id: 'archived', label: 'Arsip', hint: '', total: 0, cards: [] },
  ],
}

const detail = {
  ...card,
  body: 'Buat poster promo untuk koleksi November.',
  result: 'Poster promo November sudah siap.',
  attempts: 1,
  source: 'user',
  editable: false,
  comments: [],
  events: [],
  runs: [],
  children: [],
  attachments: [
    {
      id: 'mock-img-1080',
      name: 'gambar-carousel-1.png',
      mime: 'image/png',
      bytes: 1_240_000,
      width: 1080,
      height: 1350,
      url: '/api/artifacts/mock-img-1080',
    },
  ],
}

test('Escape di pratinjau gambar hanya menutup pratinjau, panel tugas dan catatan tetap', async ({ page }) => {
  await page.route('**/bff/api/tasks/board**', (route) => route.fulfill({ json: board }))
  await page.route(`**/bff/api/tasks/${ID}`, (route) => route.fulfill({ json: detail }))

  await open(page, '/#/kanban')
  await expect(page.getByRole('heading', { name: 'Jadwal & tugas' })).toBeVisible({ timeout: 20_000 })

  await page.locator('.kcard').filter({ hasText: 'Buat poster promo' }).locator('.kc-link').click()
  const panel = page.locator('dialog.dlg')
  await expect(panel).toBeVisible()
  await expect(panel.getByText('Poster promo November sudah siap.')).toBeVisible()

  const note = page.getByPlaceholder(/Tulis catatan untuk/)
  await expect(note).toBeVisible()
  await note.fill(NOTE)

  await page.getByRole('button', { name: 'Perbesar gambar: gambar-carousel-1.png' }).click()
  const lightbox = page.locator('dialog.lb')
  await expect(lightbox).toBeVisible()
  await expect(lightbox.locator('img.lb-img')).toBeVisible()

  await page.keyboard.press('Escape')

  await expect(lightbox).toBeHidden()
  await expect(panel).toBeVisible()
  await expect(note).toHaveValue(NOTE)
})
