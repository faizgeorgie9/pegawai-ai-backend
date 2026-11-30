import { mkdir, writeFile } from 'node:fs/promises'
import path from 'node:path'
import { request } from '@playwright/test'

// Cek BFF sekali di awal, lalu masuk sekali lewat API dan simpan token sebagai storage state.
// Semua tes memakai state itu; hanya tes "masuk" yang memulai tanpa sesi.
const BFF = process.env.E2E_BFF_URL ?? 'http://127.0.0.1:8090'
const APP = process.env.E2E_BASE_URL ?? 'http://localhost:5210'
const EMAIL = process.env.E2E_EMAIL ?? 'admin@pegawai.ai'
const PASSWORD = process.env.E2E_PASSWORD ?? 'Admin1234!'
const STATE = path.join(process.cwd(), 'e2e', '.auth', 'state.json')

export default async function globalSetup() {
  const api = await request.newContext({ baseURL: BFF, timeout: 10_000 })
  try {
    let health
    try {
      health = await api.get('/api/health')
    } catch {
      throw new Error(
        `BFF belum hidup di ${BFF}. Uji ujung-ke-ujung membutuhkan BFF untuk masuk dan membaca data.\n` +
          'Nyalakan Postgres lalu BFF (lihat README frontend), kemudian jalankan `npm run e2e` lagi.',
      )
    }
    const body = health.ok() ? ((await health.json().catch(() => ({}))) as { db?: boolean }) : {}
    if (!health.ok() || body.db !== true) {
      throw new Error(
        `BFF menjawab tetapi basis datanya belum siap di ${BFF} (status ${health.status()}, db ${String(body.db)}).\n` +
          'Pastikan Postgres berjalan dan BFF sudah selesai memuat migrasi, lalu jalankan `npm run e2e` lagi.',
      )
    }

    const login = await api.post('/api/auth/login', { data: { email: EMAIL, password: PASSWORD } })
    if (!login.ok()) {
      throw new Error(
        `Masuk ke BFF gagal (status ${login.status()}) untuk ${EMAIL}.\n` +
          'Periksa E2E_EMAIL/E2E_PASSWORD atau pastikan akun uji ada, lalu jalankan `npm run e2e` lagi.',
      )
    }
    const { token } = (await login.json()) as { token?: string }
    if (!token) throw new Error('BFF tidak mengirim token setelah masuk. Uji ujung-ke-ujung tidak bisa memakai sesi.')

    await mkdir(path.dirname(STATE), { recursive: true })
    await writeFile(
      STATE,
      JSON.stringify({
        cookies: [],
        origins: [{ origin: APP, localStorage: [{ name: 'pegawai_ai_token', value: token }] }],
      }),
      'utf8',
    )
  } finally {
    await api.dispose()
  }
}
