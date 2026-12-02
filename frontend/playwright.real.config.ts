import { defineConfig, devices } from '@playwright/test'

// Wiring check against the real BFF: `npm run dev` (no mock, no __mock scenarios) plus the BFF and
// Postgres from the README. The mock suite in playwright.config.ts ignores `real-*.spec.ts`; this
// config runs only those files, on its own port, so both suites can live side by side.
const PORT = 5211
const BASE = `http://localhost:${PORT}`
process.env.E2E_BASE_URL = BASE // global-setup writes the login token for this origin

export default defineConfig({
  testDir: './e2e',
  testMatch: /real-.*\.spec\.ts/,
  workers: 1,
  fullyParallel: false,
  retries: 0,
  timeout: 60_000,
  expect: { timeout: 15_000 },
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
    command: `npm run dev -- --port ${PORT} --strictPort`,
    url: BASE,
    reuseExistingServer: process.env.E2E_REUSE === '1',
    timeout: 120_000,
    stdout: 'ignore',
    stderr: 'pipe',
  },
})
