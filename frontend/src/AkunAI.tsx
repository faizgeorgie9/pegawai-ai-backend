import { AiAccounts } from './ai-accounts'
import { PageHead } from './ui-basic'
import './pages.css'

// Alat admin › Kunci layanan AI. It used to be a Pengaturan section; the keys are maintenance, not business settings.
export default function AkunAI() {
  return (
    <section className="page">
      <a className="back" href="#/alat-admin">
        Alat admin
      </a>
      <PageHead title="Kunci layanan AI" sub="Kunci akses penyedia AI yang dipakai pegawai Anda. Simpan hanya kunci milik sendiri." />
      <AiAccounts />
    </section>
  )
}
