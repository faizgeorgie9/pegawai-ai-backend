// K8 screenshots for the Karyawan-AI screens (mock package fixtures, real login for /me and /bots).
// Run when Postgres+BFF are up and `npm run dev:mock -- --port 5220 --strictPort` is serving:
//   node scripts/k8-shots.mjs
// Writes docs-kaf/sprint6/after/k8-*.png at 1280x800 and 375x812, light and dark.
import { mkdir } from 'node:fs/promises'
import path from 'node:path'
import { chromium } from '@playwright/test'

const BFF = process.env.K8_BFF ?? 'http://127.0.0.1:8090'
const APP = process.env.K8_APP ?? 'http://localhost:5220'
const OUT = path.resolve(process.cwd(), '..', 'docs-kaf', 'sprint6', 'after')

const login = await fetch(`${BFF}/api/auth/login`, {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({ email: process.env.K8_EMAIL ?? 'admin@pegawai.ai', password: process.env.K8_PASSWORD ?? 'Admin1234!' }),
})
if (!login.ok) throw new Error(`Login BFF gagal (${login.status}). Pastikan BFF dan Postgres hidup.`)
const { token } = await login.json()

const MOCK = JSON.stringify({ templates: 'packages', features: 'on', onboarding: 'off' })
const PROFILE = JSON.stringify({
  brand_name: 'Colorbox',
  industry: 'Fashion',
  business_description: 'Toko kaos grafis untuk anak muda.',
  jam_operasional: 'Senin–Sabtu 09.00–20.00',
  kontak_eskalasi: '0812-0000-0000',
})
const BOT = JSON.stringify({
  bots: [
    {
      id: 'rina-mock',
      name: 'Rina',
      role: 'Layanan pelanggan',
      team: 'Layanan Pelanggan',
      color: 'sky',
      builtin: false,
      status: 'idle',
      activity: '',
      about: 'Menjawab pertanyaan pelanggan di WhatsApp.',
      persona: 'Menjawab pertanyaan pelanggan di WhatsApp dan meneruskan kasus sulit ke Anda.',
      created_at: new Date().toISOString(),
      model: null,
      provider: null,
      reasoning_effort: null,
      template: 'CS-01',
      template_code: 'CS-01',
    },
  ],
  groups: [],
  seq: 1,
})

await mkdir(OUT, { recursive: true })
const browser = await chromium.launch()
const errors = []

for (const theme of ['terang', 'gelap']) {
  for (const width of [1280, 375]) {
    const height = width === 375 ? 812 : 800
    const context = await browser.newContext({ viewport: { width, height }, deviceScaleFactor: 1 })
    await context.addInitScript(
      ({ token, mock, theme }) => {
        localStorage.setItem('pegawai_ai_token', token)
        localStorage.setItem('pa.mock', mock)
        localStorage.setItem('pa.mock.latency', '0')
        localStorage.setItem('pegawai-ai.admin-mode', '0') // the audience view: no technical tags
        if (theme === 'gelap') localStorage.setItem('pa.theme', 'dark')
        else localStorage.removeItem('pa.theme')
      },
      { token, mock: MOCK, theme },
    )
    const page = await context.newPage()
    page.on('console', (m) => {
      if (m.type() === 'error') errors.push(`${theme}-${width}: ${m.text()}`)
    })
    page.on('pageerror', (e) => errors.push(`${theme}-${width}: ${e.message}`))
    page.on('response', (r) => {
      if (r.status() >= 400) errors.push(`${theme}-${width}: ${r.status()} ${r.url()}`)
    })

    const shot = async (name) => {
      await page.waitForTimeout(250)
      await page.screenshot({ path: path.join(OUT, `k8-${name}-${width}-${theme}.png`) })
      const overflow = await page.evaluate(() => Math.max(document.documentElement.scrollWidth, document.body.scrollWidth) - window.innerWidth)
      if (overflow > 1) errors.push(`${theme}-${width}: ${name} overflows ${overflow}px`)
    }

    // 1. Profil Bisnis in onboarding.
    await page.goto(`${APP}/#/mulai`)
    await page.getByRole('heading', { name: 'Kenali usaha Anda dulu' }).waitFor({ timeout: 30_000 })
    await shot('mulai-profil')

    // 2. Kind of business after saving the profile.
    await page.getByLabel('Nama usaha').fill('Colorbox')
    await page.getByLabel('Bidang usaha').fill('Fashion')
    await page.getByLabel('Tentang usaha').fill('Toko kaos grafis untuk anak muda.')
    await page.getByLabel('Jam operasional').fill('Senin–Sabtu 09.00–20.00')
    await page.getByLabel('Kontak eskalasi').fill('0812-0000-0000')
    await page.getByRole('button', { name: 'Simpan dan lanjut' }).click()
    await page.getByRole('heading', { name: 'Usaha Anda bergerak di bidang apa?' }).waitFor()
    await shot('mulai-usaha')

    // 3. Suggested package roles.
    await page.getByRole('button', { name: /Fashion dan pakaian/ }).click()
    await page.getByRole('button', { name: 'Lanjut' }).click()
    const cs = page.getByRole('checkbox', { name: /^Layanan pelanggan/ })
    await cs.waitFor()
    await cs.scrollIntoViewIfNeeded()
    await shot('mulai-pilih')

    // 4. New-employee dialog with package roles grouped by division.
    await page.evaluate((profile) => localStorage.setItem('pa.mock.profile', profile), PROFILE)
    await page.goto(`${APP}/#/agen/baru`)
    await page.getByRole('heading', { name: 'Pegawai baru' }).waitFor()
    const dialogRole = page.getByRole('button', { name: /Layanan pelanggan/ }).first()
    await dialogRole.scrollIntoViewIfNeeded().catch(() => undefined)
    await shot('dialog-paket')

    // 5. Profil Bisnis in Pengaturan.
    await page.goto(`${APP}/#/pengaturan/profil-bisnis`)
    await page.getByRole('heading', { name: 'Profil Bisnis' }).waitFor()
    await shot('pengaturan-profil')

    // 6. Package employee detail and 7. its Keahlian tab.
    await page.evaluate((bot) => localStorage.setItem('pa.mock.packages', bot), BOT)
    await page.goto(`${APP}/#/agen/rina-mock`)
    await page.getByRole('heading', { name: /Ketentuan dari paket/ }).waitFor({ timeout: 30_000 })
    await page.getByRole('heading', { name: /Ketentuan dari paket/ }).scrollIntoViewIfNeeded()
    await shot('agen-paket-ringkasan')
    await page.getByRole('tab', { name: 'Keahlian' }).click()
    await page.getByRole('heading', { name: 'Keahlian bawaan' }).waitFor()
    await page.getByRole('heading', { name: 'Keahlian bawaan' }).scrollIntoViewIfNeeded()
    await shot('agen-paket-keahlian')

    await context.close()
  }
}

await browser.close()
if (errors.length) {
  console.error(`Console errors:\n${errors.join('\n')}`)
  process.exitCode = 1
} else {
  console.log(`Screenshots written to ${OUT}`)
}
