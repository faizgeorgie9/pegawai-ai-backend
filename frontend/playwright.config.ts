import { defineConfig, devices } from '@playwright/test'

// Uji ujung-ke-ujung berjalan pada `npm run dev:mock` di port sendiri (5210), supaya `npm run dev`
// milik pengembang lain tidak terganggu. BFF tetap wajib hidup: login memakai BFF sungguhan dan
// hanya sekali (e2e/global-setup.ts menyimpan token ke e2e/.auth/state.json).
const PORT = 5210
const BASE = `http://localhost:${PORT}`

export default defineConfig({
  testDir: './e2e',
  // Uji gerbang nyata punya konfigurasinya sendiri (playwright.real.config.ts, `npm run e2e:real`).
  testIgnore: /real-.*\.spec\.ts/,
  // Satu worker: tes ini berbagi BFF dan mock di origin yang sama; hasilnya stabil dan totalnya
  // tetap di bawah tiga menit.
  workers: 1,
  fullyParallel: false,
  forbidOnly: !!process.env.CI,
  retries: 0,
  timeout: 45_000,
  expect: { timeout: 10_000 },
  reporter: [['list']],
  globalSetup: './e2e/global-setup.ts',
  use: {
    baseURL: BASE,
    storageState: 'e2e/.auth/state.json',
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
  },
  projects: [{ name: 'chromium', use: { ...devices['Desktop Chrome'], viewport: { width: 1280, height: 800 } } }],
  webServer: {
    command: `npm run dev:mock -- --port ${PORT} --strictPort`,
    url: BASE,
    // Never silently test a server left over from another checkout; opt in with E2E_REUSE=1.
    reuseExistingServer: process.env.E2E_REUSE === '1',
    timeout: 120_000,
    stdout: 'ignore',
    stderr: 'pipe',
  },
})
