// K8 against the real BFF: the same flow as the mock spec, but with the packages the backend really serves.
// It fills Profil Bisnis only when it is still incomplete, so reruns are cheap. The created employee is removed
// at the end (best effort) to keep the account's bot list from filling up.
import { expect, test } from '@playwright/test'

const REQUIRED_VALUES: Record<string, string> = {
  brand_name: 'Colorbox Uji',
  industry: 'Fashion',
  business_description: 'Toko kaos grafis untuk anak muda.',
  jam_operasional: 'Senin–Sabtu 09.00–20.00',
  kontak_eskalasi: '0812-0000-0000',
}

test('real BFF: Profil Bisnis lalu pegawai paket CS-01 dengan keahlian bawaan', async ({ page }) => {
  test.setTimeout(180_000)
  const name = `Uji K8 ${Date.now().toString().slice(-6)}`
  let createdId = ''
  try {
    await page.goto('/#/mulai')

    // The form appears only when the account has no complete Profil Bisnis yet.
    const profileHeading = page.getByRole('heading', { name: 'Kenali usaha Anda dulu' })
    if (await profileHeading.isVisible().catch(() => false)) {
      const fields = await page.evaluate(async () => {
        const token = localStorage.getItem('pegawai_ai_token') ?? ''
        const res = await fetch('/bff/api/business-profile', { headers: { Authorization: `Bearer ${token}` } })
        return res.ok ? ((await res.json()) as { fields?: { key: string; label: string; required: boolean }[] }) : { fields: [] }
      })
      for (const f of fields.fields ?? []) {
        if (!f.required) continue
        await page.getByLabel(f.label, { exact: false }).fill(REQUIRED_VALUES[f.key] ?? 'Untuk uji coba')
      }
      await page.getByRole('button', { name: 'Simpan dan lanjut' }).click()
    }

    await expect(page.getByRole('heading', { name: 'Usaha Anda bergerak di bidang apa?' })).toBeVisible({ timeout: 30_000 })
    await page.getByRole('button', { name: /Fashion dan pakaian/ }).click()
    await page.getByRole('button', { name: 'Lanjut' }).click()

    const cs = page.getByRole('checkbox', { name: /^Layanan pelanggan/ })
    await expect(cs).toBeVisible({ timeout: 30_000 })
    // The five builtin employees already have their suggested names; hire only the package employee.
    for (const name of [/^Penulis naskah dan caption/, /^Perancang visual/, /^Penjawab pelanggan/]) {
      const box = page.getByRole('checkbox', { name })
      if (await box.isChecked()) await box.uncheck()
    }
    await cs.check()
    await page.getByLabel('Nama untuk Layanan pelanggan').fill(name)
    const create = page.getByRole('button', { name: /^Buat \d+ pegawai$/ })
    await create.click()

    await expect(page.getByRole('heading', { name: 'Tim Anda siap' })).toBeVisible({ timeout: 150_000 })
    const row = page.locator('li.start-done', { hasText: name })
    await row.getByRole('link', { name: 'Lihat' }).click()
    await page.waitForURL(/#\/agen\//)
    createdId = await page.evaluate(() => location.hash.split('/')[2] ?? '')

    await expect(page.getByRole('heading', { name: /Ketentuan dari paket/ })).toBeVisible({ timeout: 30_000 })
    await expect(page.getByRole('heading', { name: 'Perlu persetujuan Anda' })).toBeVisible()

    await page.getByRole('tab', { name: 'Keahlian' }).click()
    await expect(page.getByRole('heading', { name: 'Keahlian bawaan' })).toBeVisible({ timeout: 30_000 })
    await expect(page.getByRole('heading', { name: 'Cara kerja khusus' })).toBeVisible()
  } finally {
    if (createdId) {
      await page
        .evaluate(async (id) => {
          const token = localStorage.getItem('pegawai_ai_token') ?? ''
          await fetch(`/bff/api/bots/${encodeURIComponent(id)}`, { method: 'DELETE', headers: { Authorization: `Bearer ${token}` } })
        }, createdId)
        .catch(() => undefined)
    }
  }
})
