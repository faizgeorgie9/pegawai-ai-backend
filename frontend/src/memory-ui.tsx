// Ingatan tab of one employee: what it remembers, in plain language, in two groups:
// "Yang diingat tentang usaha Anda" (USER.md) and "Catatan kerja pegawai" (MEMORY.md).
// Each group shows its own capacity as a percent; a delete is confirmed in place. A 409 means the
// note changed after this list loaded, so the list reloads and the reader is told gently.
// Employees see the tab read-only: no delete control is rendered, and the BFF refuses their delete too.
import { useCallback, useEffect, useRef, useState } from 'react'
import { ApiError, api, errText } from './bff'
import type { Bot, MemoryItem } from './bff'
import { useIsAdmin } from './adminMode'
import { ErrorLine } from './ui'
import { Preparing } from './ai-alive'
import { Empty, useLoad } from './ui-basic'
import './memory.css'

// A line that came from a technical run (a filesystem path, a script or a data file), not from the business
// conversation. Owners never see it; admins can still read and delete it behind the quiet disclosure below.
const TECH_NOTE = /(^|\s)([A-Za-z]:\\|\/Users\/|\/home\/|~\/|skills\/|research\/)|\.(?:py|md|json|ya?ml|toml|sh|ts|tsx|js|jsx)\b/i

// One group: its heading, its capacity sentence and calm bar, then its notes. The sentence carries the
// meaning, so the bar never has to do it alone.
function Group({
  title,
  empty,
  used,
  max,
  items,
  name,
  readOnly,
  askId,
  busy,
  anyBusy,
  onAsk,
  onCancel,
  onDelete,
}: {
  title: string
  empty: string
  used: number
  max: number
  items: MemoryItem[]
  name: string
  readOnly: boolean
  askId: string
  busy: string
  anyBusy: boolean
  onAsk: (id: string) => void
  onCancel: () => void
  onDelete: (item: MemoryItem) => void
}) {
  // Share of the group's capacity as a whole percent; display only, never a limit check.
  const pct = max > 0 ? Math.min(100, Math.round((used / max) * 100)) : 0
  const cap = `Ingatan terisi ${pct}%`
  const technical = items.filter((item) => TECH_NOTE.test(item.text))
  const plain = items.filter((item) => !TECH_NOTE.test(item.text))
  const row = (item: MemoryItem) => (
    <MemRow
      key={item.id}
      item={item}
      name={name}
      readOnly={readOnly}
      asking={askId === item.id}
      busy={busy === item.id}
      anyBusy={anyBusy}
      onAsk={() => onAsk(item.id)}
      onCancel={onCancel}
      onDelete={() => void onDelete(item)}
    />
  )
  return (
    <div className="mem-group">
      <div className="mem-group-head">
        <h3>{title}</h3>
        <span className="mem-cap">{cap}</span>
      </div>
      <span className="set-meter" role="progressbar" aria-label={cap} aria-valuemin={0} aria-valuemax={100} aria-valuenow={pct}>
        <span style={{ width: `${pct}%` }} />
      </span>
      {plain.length === 0 && technical.length === 0 && <p className="empty-box quiet small">{empty}</p>}
      {plain.length > 0 && <ul className="mem-list">{plain.map(row)}</ul>}
      {!readOnly && technical.length > 0 && (
        <details className="mem-tech">
          <summary>Catatan teknis ({technical.length})</summary>
          <ul className="mem-list">{technical.map(row)}</ul>
        </details>
      )}
    </div>
  )
}

function MemRow({
  item,
  name,
  readOnly,
  asking,
  busy,
  anyBusy,
  onAsk,
  onCancel,
  onDelete,
}: {
  item: MemoryItem
  name: string
  readOnly: boolean
  asking: boolean
  busy: boolean
  anyBusy: boolean
  onAsk: () => void
  onCancel: () => void
  onDelete: () => void
}) {
  const cancel = useRef<HTMLButtonElement>(null)
  // The "Hapus" button that opened this confirmation unmounts; keep keyboard focus on the safe action.
  useEffect(() => {
    if (asking) cancel.current?.focus()
  }, [asking])
  return (
    <li className={asking ? 'mem-item is-asking' : 'mem-item'}>
      <p className="mem-text">{item.text}</p>
      {asking ? (
        <div className="mem-ask" role="group" aria-label="Konfirmasi hapus catatan">
          <p>
            Hapus catatan ini? {name} akan melupakannya di obrolan berikutnya. Tidak bisa dibatalkan.
          </p>
          <div className="confirm-actions">
            <button className="btn danger sm" disabled={busy} onClick={onDelete}>
              {busy ? 'Menghapus...' : 'Ya, hapus'}
            </button>
            <button ref={cancel} className="btn quiet-btn sm" disabled={busy} onClick={onCancel}>
              Batal
            </button>
          </div>
        </div>
      ) : readOnly ? null : (
        <button
          className="btn quiet-btn danger-text sm"
          aria-label={`Hapus catatan: ${item.text.slice(0, 60)}`}
          disabled={anyBusy}
          onClick={onAsk}
        >
          Hapus
        </button>
      )}
    </li>
  )
}

export function AgentMemory({ bot }: { bot: Bot }) {
  const admin = useIsAdmin()
  const memFn = useCallback(() => api.memory(bot.id), [bot.id])
  const mem = useLoad(memFn)
  const [askId, setAskId] = useState('')
  const [clearAsk, setClearAsk] = useState(false)
  const [busy, setBusy] = useState('')
  const [problem, setProblem] = useState('')
  const [notice, setNotice] = useState('')
  const clearCancel = useRef<HTMLButtonElement>(null)
  useEffect(() => {
    if (clearAsk) clearCancel.current?.focus()
  }, [clearAsk])

  // One confirmation at a time: opening a row's confirmation closes the clear-all one, and the other way round.
  function askRow(id: string) {
    setClearAsk(false)
    setNotice('')
    setAskId(id)
  }
  function askClear() {
    setAskId('')
    setNotice('')
    setClearAsk(true)
  }

  async function remove(item: MemoryItem) {
    setBusy(item.id)
    setProblem('')
    setNotice('')
    try {
      await api.deleteMemoryItem(bot.id, item.id)
      setAskId('')
      setNotice('Catatan dihapus.')
      mem.retry()
    } catch (e) {
      // 409: the note changed between the read and the delete. Reload and say so without blaming anyone.
      if (e instanceof ApiError && e.status === 409) {
        setAskId('')
        setNotice('Catatan ini baru saja berubah, jadi daftar sudah diperbarui. Silakan lihat lagi.')
        mem.retry()
      } else {
        setProblem(errText(e))
      }
    } finally {
      setBusy('')
    }
  }

  async function clear() {
    setBusy('all')
    setProblem('')
    setNotice('')
    try {
      await api.clearMemory(bot.id)
      setClearAsk(false)
      setNotice(`Ingatan ${bot.name} sudah dikosongkan.`)
      mem.retry()
    } catch (e) {
      setProblem(errText(e))
    } finally {
      setBusy('')
    }
  }

  const d = mem.state === 'ok' ? mem.data : undefined
  const total = d ? d.items.length + d.aboutYou.length : 0

  return (
    <div className="cbox">
      <h2>Ingatan {bot.name}</h2>
      <p className="quiet">Hal-hal yang diingat {bot.name} supaya Anda tidak perlu mengulang.</p>
      <p className="quiet small">
        Catatan ini dipakai bersama semua orang yang memakai {bot.name}.
        {admin && total > 0 ? ' Riwayat obrolan tidak ikut berubah saat catatan dihapus.' : ''}
      </p>

      {problem && (
        <p className="problem-bar small" role="alert">
          {problem}
        </p>
      )}
      {notice && (
        <p className="mem-notice" role="status">
          {notice}
        </p>
      )}

      {mem.state === 'loading' && <Preparing what={`ingatan ${bot.name}`} min={200} />}
      {mem.state === 'error' && <ErrorLine text={mem.error} onRetry={mem.retry} />}

      {d && total === 0 && (
        <Empty title="Belum ada yang diingat">
          Pegawai belum mengingat apa pun. Ingatan bertambah saat Anda mengobrol.
        </Empty>
      )}

      {d && total > 0 && (
        <>
          <Group
            title="Yang diingat tentang usaha Anda"
            empty="Belum ada catatan tentang usaha Anda."
            used={d.aboutLimit.used}
            max={d.aboutLimit.max}
            items={d.aboutYou}
            name={bot.name}
            readOnly={!admin}
            askId={askId}
            busy={busy}
            anyBusy={!!busy}
            onAsk={askRow}
            onCancel={() => setAskId('')}
            onDelete={remove}
          />
          <Group
            title="Catatan kerja pegawai"
            empty="Belum ada catatan kerja."
            used={d.limit.used}
            max={d.limit.max}
            items={d.items}
            name={bot.name}
            readOnly={!admin}
            askId={askId}
            busy={busy}
            anyBusy={!!busy}
            onAsk={askRow}
            onCancel={() => setAskId('')}
            onDelete={remove}
          />
        </>
      )}

      {d && total > 0 && admin && !clearAsk && (
        <button className="btn quiet-btn danger-text mem-clear" onClick={askClear} disabled={!!busy}>
          Lupakan semua
        </button>
      )}
      {d && total > 0 && admin && clearAsk && (
        <div className="mem-confirm" role="alert">
          <p>
            Lupakan semua yang diingat {bot.name}? Catatan tentang usaha Anda dan catatan kerja ikut terhapus. Riwayat obrolan dan dokumen di
            Pengetahuan tidak berubah. Tindakan ini tidak bisa dibatalkan.
          </p>
          <div className="confirm-actions">
            <button className="btn danger" disabled={busy === 'all'} onClick={() => void clear()}>
              {busy === 'all' ? 'Melupakan...' : 'Ya, lupakan semua'}
            </button>
            <button ref={clearCancel} className="btn quiet-btn" disabled={busy === 'all'} onClick={() => setClearAsk(false)}>
              Batal
            </button>
          </div>
        </div>
      )}

      {!admin && <p className="quiet small">Hanya Pemilik dan Admin yang bisa menghapus catatan.</p>}
    </div>
  )
}
