import { PageHead } from './ui-basic'
import { StaggerDiv } from './stagger'
import './pages.css'

type Tool = { href: string; name: string; hint: string; note?: string }

// The Pegawai AI team's workbench: the screens it uses to check and test the employees of every workspace.
// Each row opens a real screen; the old addresses of those screens still work, so a stored link lands here too.
export default function AlatAdmin() {
  const groups: { title: string; rows: Tool[] }[] = [
    {
      title: 'Menguji',
      rows: [
        { href: '#/alat-admin/cs', name: 'Uji jawaban pelanggan', hint: 'Coba pertanyaan pelanggan dan lihat draf jawabannya.' },
        { href: '#/alat-admin/uji', name: 'Evaluasi mutu', hint: 'Jalankan skenario uji dan beri nilai 1–5.' },
      ],
    },
    {
      title: 'Memeriksa',
      rows: [
        { href: '#/alat-admin/aktivitas', name: 'Catatan kerja', hint: 'Riwayat perintah dan hasil pegawai AI.' },
        { href: '#/alat-admin/kemampuan', name: 'Alat & kemampuan', hint: 'Aplikasi dan kemampuan yang aktif untuk pegawai AI.' },
        { href: '#/alat-admin/permintaan-paket', name: 'Permintaan paket', hint: 'Setujui atau tolak permintaan ganti paket dari pemilik usaha.' },
      ],
    },
    {
      title: 'Lanjutan',
      rows: [
        { href: '#/alat-admin/komputer', name: 'Kendali komputer', hint: 'Belum aktif di akun ini.', note: 'Belum aktif' },
      ],
    },
  ]
  return (
    <section className="page alat-page">
      <PageHead title="Alat admin" sub="Alat bantu untuk memeriksa dan menguji pegawai AI. Tidak ada pesan sungguhan yang terkirim." />
      <StaggerDiv className="alat-groups">
        {groups.map((g) => (
          <section key={g.title} className="panel-card alat-group" aria-labelledby={'alat-' + g.title}>
            <h2 id={'alat-' + g.title}>{g.title}</h2>
            <ul className="ledger">
              {g.rows.map((t) => (
                <li key={t.href}>
                  <a className="ledger-row alat-row" href={t.href}>
                    <span className="ledger-main">
                      <b>{t.name}</b>
                      <small>{t.hint}</small>
                    </span>
                    {t.note ? <span className="pill plain">{t.note}</span> : <span className="alat-go" aria-hidden="true">›</span>}
                  </a>
                </li>
              ))}
            </ul>
          </section>
        ))}
      </StaggerDiv>
    </section>
  )
}
