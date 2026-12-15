import { useCallback, useRef, useState } from 'react'
import { api, errText } from './bff'
import type { KbItem } from './bff'
import { useAdminMode } from './adminMode'
import { readConnections, readKb } from './data'
import { forgetReads } from './session-cache'
import { SourcePicker } from './pick-ui'
import { DriveLink, KB_ACCEPT, KB_KIND, KB_TYPES_TEXT, KbPreview, bytes, needsDrive } from './kb-ui'
import { DOTS, ErrorLine, Icon } from './ui'
import { Preparing } from './ai-alive'
import { PageHead, useLoad } from './ui-basic'
import './pages.css'
import './workspace.css'

// #/pengetahuan: what the business teaches its agents (files and links). Same list the chat attachment feeds.
const STATUS_TEXT = { processing: 'Memproses', ready: 'Tersimpan', failed: 'Gagal' } as const
const dayOf = (iso: string | null) => (iso ? new Date(iso).toLocaleDateString('id-ID', { day: 'numeric', month: 'short', year: 'numeric' }) : '–')

// The user's own sources (files and links added here or from the chat). The BFF keeps them per user and gives the best
// matching excerpts to every agent, citing the source name.
export function MySources() {
  const admin = useAdminMode()
  const [n, setN] = useState(0)
  // eslint-disable-next-line react-hooks/exhaustive-deps
  const fn = useCallback(() => {
    if (n > 0) forgetReads('kb-items')
    return readKb()
  }, [n])
  const items = useLoad(fn)
  const file = useRef<HTMLInputElement>(null)
  const connFn = useCallback(() => readConnections(), [])
  const conn = useLoad(connFn)
  const [url, setUrl] = useState('')
  const [find, setFind] = useState('')
  const [busy, setBusy] = useState('')
  const [problem, setProblem] = useState('')
  const [asking, setAsking] = useState<string | null>(null)
  const [picker, setPicker] = useState<'gdrive' | null>(null)
  const [refreshing, setRefreshing] = useState<string | null>(null)
  const [viewing, setViewing] = useState<KbItem | null>(null)
  async function add(label: string, work: () => Promise<KbItem>) {
    setBusy(label)
    setProblem('')
    try {
      const i = await work()
      if (i.status === 'failed') setProblem(`${i.source ?? i.name}: ${i.error ?? 'gagal diproses.'}`)
      else if (i.kind !== 'file') setUrl('')
    } catch (e) {
      setProblem(errText(e))
    }
    setBusy('')
    setN((x) => x + 1)
  }
  // One file after another (keeps server load low); every failure is listed, the rest still upload.
  async function addMany(files: File[]) {
    setProblem('')
    const bad: string[] = []
    for (const [i, f] of files.entries()) {
      setBusy(files.length > 1 ? `${f.name} (${i + 1} dari ${files.length})` : f.name)
      try {
        const r = await api.kbUpload(f)
        if (r.status === 'failed') bad.push(`${f.name}: ${r.error ?? 'gagal diproses.'}`)
      } catch (e) {
        bad.push(`${f.name}: ${errText(e)}`)
      }
      setN((x) => x + 1)
    }
    setBusy('')
    setProblem(bad.join(' · '))
  }
  async function refresh(id: string) {
    setRefreshing(id)
    setProblem('')
    try {
      await api.kbRefresh(id)
    } catch (e) {
      setProblem(errText(e))
    }
    setRefreshing(null)
    setN((x) => x + 1)
  }
  async function remove(id: string) {
    try {
      await api.kbDelete(id)
    } catch (e) {
      setProblem(errText(e))
    }
    setAsking(null)
    setN((x) => x + 1)
  }
  const all = items.data ?? []
  const q = find.trim().toLowerCase()
  const shown = q ? all.filter((i) => `${i.name} ${i.source ?? ''}`.toLowerCase().includes(q)) : all
  return (
    <>
      <PageHead
        title="Pengetahuan bisnis"
        sub="Bahan yang dibaca pegawai AI: profil bisnis, produk, dan kebijakan."
        actions={
          admin ? (
            <>
              <button className="btn primary" disabled={!!busy} onClick={() => file.current?.click()}>
                Unggah berkas
              </button>
              <button className="btn outline" disabled={!!busy} onClick={() => setPicker('gdrive')}>
                Pilih dari Google Drive
              </button>
            </>
          ) : undefined
        }
      />
      <div className="kb-sec kb-fit">
        <input
          ref={file}
          type="file"
          hidden
          multiple
          accept={KB_ACCEPT}
          aria-label="Pilih berkas"
          onChange={(e) => {
            const fs = Array.from(e.target.files ?? [])
            e.target.value = ''
            if (fs.length) void addMany(fs)
          }}
        />
        <p className="quiet small kb-intro">Semua pegawai AI membaca ini dan menyebut sumbernya.</p>
        {!admin && (
          <p className="quiet small ro-note" role="note">
            Hanya pemilik atau admin usaha yang dapat menambah, memperbarui, atau menghapus pengetahuan.
          </p>
        )}
        {admin && (
          <form
            className="set-inline kb-link-form"
            onSubmit={(e) => {
              e.preventDefault()
              if (url.trim()) void add(url.trim(), () => api.kbAddLink(url.trim()))
            }}
          >
            <input value={url} onChange={(e) => setUrl(e.target.value)} placeholder="Tempel link website atau Drive" aria-label="Alamat web atau link Google Drive" inputMode="url" />
            <button className="btn outline" type="submit" disabled={!!busy || !url.trim()}>
              Tambah link
            </button>
          </form>
        )}
        <p className="quiet small">{KB_TYPES_TEXT}.</p>
        {conn.state === 'ok' && !conn.data?.some((c) => c.provider === 'gdrive' && (c.status === 'connected' || c.status === 'needs_scope')) && (
          <p className="quiet small">
            Hubungkan Google Drive di menu{' '}
            <a className="kb-link" href="#/aplikasi">
              Aplikasi
            </a>
            .
          </p>
        )}
        {problem && (
          <p className="problem-bar small" role="alert">
            {problem}
            {needsDrive(problem) && <DriveLink />}
          </p>
        )}
        <header className="kb-list-head">
          <h2>
            Tersimpan{items.data && <span className="quiet"> · {items.data.length}</span>}
          </h2>
          {items.data && items.data.length > 8 && (
            <input type="search" className="kb-find" value={find} onChange={(e) => setFind(e.target.value)} placeholder="Cari dokumen" aria-label="Cari dokumen" />
          )}
        </header>
        <div className="kb-scroll">
          {items.state === 'loading' && !items.data && <Preparing what="sumber pengetahuan" min={200} />}
          {items.state === 'error' && !items.data && <ErrorLine text={items.error} onRetry={items.retry} />}
          {busy && (
            <div className="kb-row" data-s="processing" aria-live="polite">
              <span className="pill cap-mock">Memproses</span>
              <b className="kb-rname">{busy}</b>
            </div>
          )}
          {items.data?.length === 0 && !busy && (
            <div className="kb-empty">
              <b>Belum ada materi.</b>
              <p className="quiet">Unggah dokumen usaha Anda agar pegawai lebih paham usaha Anda.</p>
            </div>
          )}
          {all.length > 0 && shown.length === 0 && (
            <p className="quiet kb-empty">
              Tidak ada yang cocok. Coba kata lain.{' '}
              <button type="button" className="btn link small" onClick={() => setFind('')}>
                Hapus pencarian
              </button>
            </p>
          )}
          <ul className="kb-list">
            {shown.map((i) => (
              <li key={i.id} className="kb-row" data-s={i.status}>
                {i.kind !== 'file' && <span className="pill">{KB_KIND[i.kind]}</span>}
                <div className="kb-rtext">
                  {i.kind === 'file' && <span className="sr">{KB_KIND[i.kind]}</span>}
                  {i.status === 'ready' && i.id ? (
                    <button className="kb-rname kb-open" onClick={() => setViewing(i)}>
                      {i.name}
                    </button>
                  ) : (
                    <b className="kb-rname">{i.name}</b>
                  )}
                  {i.source && (
                    <span className="meta kb-src" title={i.source}>
                      {i.source}
                    </span>
                  )}
                  <span className="meta">
                    {[i.size_bytes != null && bytes(i.size_bytes), dayOf(i.created_at)].filter(Boolean).join(' · ')}
                    {admin && i.refreshable && (
                      <button type="button" className="btn link small kb-refresh-inline" disabled={refreshing === i.id} onClick={() => void refresh(i.id as string)}>
                        {refreshing === i.id ? 'Memperbarui...' : 'Perbarui'}
                      </button>
                    )}
                  </span>
                  {i.status === 'failed' && <span className="meta bad kb-why">{i.error}</span>}
                </div>
                {i.status !== 'ready' && <span className={`pill ${i.status === 'failed' ? 'cap-blocked' : 'cap-mock'}`}>{STATUS_TEXT[i.status]}</span>}
                {i.status === 'ready' && i.id && (
                  <button className="btn quiet-btn sm" aria-label={`Lihat ${i.name}`} onClick={() => setViewing(i)}>
                    Lihat
                  </button>
                )}
                {!admin ? null : asking === i.id ? (
                  <span className="confirm-actions" role="alert">
                    <button className="btn danger sm" onClick={() => void remove(i.id as string)}>
                      Hapus
                    </button>
                    <button className="btn quiet-btn sm" onClick={() => setAsking(null)}>
                      Batal
                    </button>
                  </span>
                ) : (
                  asking === null && (
                    <details className="kb-menu">
                      <summary className="icon-btn" aria-label={`Pilihan untuk ${i.name}`}>
                        <Icon d={DOTS} />
                      </summary>
                      <div className="popmenu" role="menu">
                        {i.refreshable && (
                          <button type="button" role="menuitem" disabled={refreshing === i.id} onClick={() => void refresh(i.id as string)}>
                            {refreshing === i.id ? 'Memperbarui...' : 'Perbarui'}
                          </button>
                        )}
                        <button type="button" role="menuitem" onClick={() => setAsking(i.id as string)}>
                          Hapus
                        </button>
                      </div>
                    </details>
                  )
                )}
              </li>
            ))}
          </ul>
          {admin && <BuiltinDocs />}
        </div>
        {viewing && <KbPreview item={viewing} onClose={() => setViewing(null)} />}
        {picker && <SourcePicker provider={picker} onClose={() => setPicker(null)} onDone={() => setN((x) => x + 1)} />}
      </div>
    </>
  )
}

// Built-in documents of the Colorbox example workflows: admin mode only. Another workspace has no builtin material,
// so the section (and its heading) is not shown at all — only its own documents are listed above.
function BuiltinDocs() {
  const fn = useCallback(() => api.knowledge(), [])
  const k = useLoad(fn)
  const docs = k.data?.docs ?? []
  if (k.state === 'loading') return null
  if (k.state === 'ok' && docs.length === 0) return null
  return (
    <div className="set-sec">
      <h2>Materi bawaan</h2>
      <p className="quiet">Sudah tersedia untuk tugas membuat konten dan melayani pelanggan.</p>
      {k.state === 'error' && <ErrorLine text={k.error} onRetry={k.retry} />}
      {k.state === 'ok' &&
        docs.map((d) => (
          <div key={d.id} className="set-doc">
            <div className="set-doc-head">
              <b>{d.title}</b>
              <span className="pill">{d.workflow === 'cs' ? 'CS' : 'Marketing'}</span>
            </div>
            <p className="quiet small">
              {d.version ? `Versi ${d.version}` : 'Tanpa nomor versi'} · {d.date ? `data per ${d.date}` : 'tanggal tidak diketahui'}
            </p>
            <ul className="set-files">
              {d.files.map((f) => (
                <li key={f.name}>{f.title}</li>
              ))}
            </ul>
          </div>
        ))}
    </div>
  )
}

export default function Pengetahuan() {
  return (
    <section className="page kb-page">
      <MySources />
    </section>
  )
}
