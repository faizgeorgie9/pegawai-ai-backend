// K8 against the real BFF: the same flow as the mock spec, but with the packages the backend really serves.
// It fills Profil Bisnis only when the form is blank, never overwrites existing values, restores the profile and
// removes the employee by its unique name in `finally`, so a run cannot leave test data behind.
import { expect, test } from '@playwright/test'
import type { Page } from '@playwright/test'

const REQUIRED_VALUES: Record<string, string> = {
  brand_name: 'Colorbox Uji',
  industry: 'Fashion',
  business_description: 'Toko kaos grafis untuk anak muda.',
  jam_operasional: 'Senin–Sabtu 09.00–20.00',
  kontak_eskalasi: '0812-0000-0000',
}

interface Profile {
  values: Record<string, string>
  fields: { key: string; label: string; required: boolean }[]
  complete: boolean
}

function readProfile(page: Page): Promise<Profile> {
  return page.evaluate(async () => {
    const token = localStorage.getItem('pegawai_ai_token') ?? ''
    const res = await fetch('/bff/api/business-profile', { headers: { Authorization: `Bearer ${token}` } })
    return res.ok ? ((await res.json()) as Profile) : { values: {}, fields: [], complete: false }
  })
}

async function restoreProfile(page: Page, profile: Profile) {
  await page.evaluate(async (values) => {
    const token = localStorage.getItem('pegawai_ai_token') ?? ''
    await fetch('/bff/api/business-profile', {
      method: 'PUT',
      headers: { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' },
      body: JSON.stringify({ values }),
    })
  }, profile.values)
}

// The employee is deleted by the unique name from this run, so a failure before the success screen (when the
// id is not known yet) cannot leave it behind.
async function deleteEmployee(page: Page, name: string, id: string) {
  await page.evaluate(
    async ({ name, id }) => {
      const token = localStorage.getItem('pegawai_ai_token') ?? ''
      const headers = { Authorization: `Bearer ${token}` }
      const res = await fetch('/bff/api/bots', { headers })
      const bots = res.ok ? ((await res.json()) as { id: string; name: string }[]) : []
      for (const bot of bots) {
        if (bot.name !== name && (!id || bot.id !== id)) continue
        await fetch(`/bff/api/bots/${encodeURIComponent(bot.id)}`, { method: 'DELETE', headers })
      }
    },
    { name, id },
  )
}

test('real BFF: Profil Bisnis lalu pegawai paket CS-01 dengan keahlian bawaan', async ({ page }) => {
  test.setTimeout(180_000)
  const name = `Uji K8 ${Date.now().toString().slice(-6)}`
  let createdId = ''
  let profile: Profile | null = null
  let profileChanged = false
  try {
    await page.goto('/#/mulai')

    // Either the loaded Profil Bisnis form (its save button exists only after the GET succeeds) or the next
    // question is the settled state. Waiting on the heading alone would match the first paint, before Mulai has
    // read the profile and skipped to the next step for a complete account.
    const profileHeading = page.getByRole('heading', { name: 'Kenali usaha Anda dulu' })
    const industryHeading = page.getByRole('heading', { name: 'Usaha Anda bergerak di bidang apa?' })
    const profileSave = page.getByRole('button', { name: 'Simpan dan lanjut' })
    await expect(profileSave.or(industryHeading)).toBeVisible({ timeout: 30_000 })

    // The form can paint for a tick before Mulai reads the profile and skips to the next question, so the
    // decision comes from the profile itself, not from which element happened to be visible.
    const current = await readProfile(page)
    profile = current
    if (!current.complete) {
      expect(await profileHeading.isVisible()).toBe(true)
      profileChanged = true
      const required = current.fields.filter((f) => f.required)
      const prefilled = required.filter((f) => (current.values[f.key] ?? '').trim() !== '')
      // Only a blank form is filled: an account that already stores values is never overwritten, and a partial
      // profile cannot be restored through PUT (it requires every required field to stay non-empty).
      expect(prefilled, 'Profil Bisnis sudah berisi data; uji ini hanya mengisi formulir kosong.').toEqual([])
      for (const f of required) {
        await page.getByLabel(f.label, { exact: false }).fill(REQUIRED_VALUES[f.key] ?? 'Untuk uji coba')
      }
      await profileSave.click()
    }

    await expect(industryHeading).toBeVisible({ timeout: 30_000 })
    await page.getByRole('button', { name: /Fashion dan pakaian/ }).click()
    await page.getByRole('button', { name: 'Lanjut' }).click()

    const cs = page.getByRole('checkbox', { name: /^Layanan pelanggan/ })
    await expect(cs).toBeVisible({ timeout: 30_000 })
    // The five builtin employees already have their suggested names; hire only the package employee.
    for (const builtin of [/^Penulis naskah dan caption/, /^Perancang visual/, /^Penjawab pelanggan/]) {
      const box = page.getByRole('checkbox', { name: builtin })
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
    await expect(page.getByRole('heading', { name: 'Menunggu persetujuan Anda' })).toBeVisible()

    await page.getByRole('tab', { name: 'Kemampuan' }).click()
    await expect(page.getByRole('heading', { name: 'Kemampuan bawaan' })).toBeVisible({ timeout: 30_000 })
    await expect(page.getByRole('heading', { name: 'Cara kerja khusus' })).toBeVisible()
  } finally {
    if (profile && profileChanged) await restoreProfile(page, profile).catch(() => undefined)
    await deleteEmployee(page, name, createdId).catch(() => undefined)
  }
})
