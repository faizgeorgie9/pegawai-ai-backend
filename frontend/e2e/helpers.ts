import type { Page } from '@playwright/test'

declare global {
  interface Window {
    __mock?: {
      set: (key: string, value: string) => void
      get: () => Record<string, string>
      reset: () => void
      latency: (ms: number) => void
      emit: (kind: 'handover') => void
    }
  }
}

// Buka satu layar dengan skenario mock yang diminta. Halaman dibuka sekali agar `__mock` tersedia,
// skenario ditulis lewat helper itu (bukan localStorage langsung), lalu layar tujuan dimuat ulang
// penuh supaya modul seperti features.ts membaca skenario baru saat boot.
export async function open(page: Page, path: string, scenario: Record<string, string> = {}): Promise<void> {
  await page.goto('/')
  await page.waitForFunction(() => typeof window.__mock?.set === 'function')
  await page.evaluate((values) => {
    const mock = window.__mock!
    mock.reset()
    mock.latency(0) // jawaban contoh langsung; tes tidak menunggu 400 ms per permintaan
    for (const [key, value] of Object.entries(values)) mock.set(key, value)
  }, scenario)
  await page.goto('about:blank')
  await page.goto(path)
}

// Tidak ada gulir mendatar: lebar dokumen tidak boleh melebihi lebar layar (toleransi 1 px pembulatan).
export async function horizontalOverflow(page: Page): Promise<number> {
  return page.evaluate(
    () => Math.max(document.documentElement.scrollWidth, document.body.scrollWidth) - window.innerWidth,
  )
}
