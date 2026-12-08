import { useEffect, useImperativeHandle, useRef, useState } from 'react'
import type { Ref } from 'react'
import { useAdminMode } from './adminMode'
import { KbAttach, KbTrayView, useKbTray } from './kb-ui'
import { RUNNING_HINT, RUNNING_PLACEHOLDER, STEER_KEY, STEER_TIP, isSteerKey } from './composerKeys'

// The message box of a chat. It owns the draft, the Knowledge tray and the textarea height, so a keystroke re-renders
// this form alone: the thread above it (which can hold a 20 KB answer) never re-renders while you type.
// Sending is delegated: the conversation screen decides between a new run, the queue and steering the live run.
export interface ChatComposerHandle {
  // Puts text back into the box unless the owner has typed something new meanwhile (a send that failed).
  restore: (text: string) => void
}

export function ChatComposer({
  handleRef,
  botName,
  running,
  canStop,
  onSend,
  onSteer,
  onStop,
}: {
  handleRef: Ref<ChatComposerHandle>
  botName: string
  running: boolean
  canStop: boolean
  onSend: (text: string, kb: string[]) => void
  onSteer: (text: string) => Promise<boolean>
  onStop: () => void
}) {
  const [draft, setDraft] = useState('')
  const kb = useKbTray(draft)
  const box = useRef<HTMLTextAreaElement>(null)
  // The keyboard hint is agent-mode detail; an employee's screen keeps only the box and the privacy line.
  const admin = useAdminMode()

  useEffect(() => {
    const el = box.current
    if (!el) return
    el.style.height = 'auto'
    el.style.height = Math.min(el.scrollHeight, 200) + 'px'
  }, [draft])

  useImperativeHandle(handleRef, () => ({ restore: (text: string) => setDraft((d) => d || text) }), [])

  function send() {
    const text = draft.trim()
    if (!text) return
    setDraft('')
    onSend(text, kb.take())
  }

  // The box empties right away (like a sent message); if it could not go out, the text comes back.
  function steer() {
    const text = draft.trim()
    if (!text) return
    setDraft('')
    void onSteer(text).then((sent) => {
      if (!sent) setDraft((d) => d || text)
    })
  }

  return (
    <>
      <form
        className="composer"
        onSubmit={(e) => {
          e.preventDefault()
          send()
        }}
      >
        <KbTrayView kb={kb} />
        <label className="sr" htmlFor="msg">
          Pesan untuk {botName}
        </label>
        <textarea
          id="msg"
          ref={box}
          rows={1}
          value={draft}
          placeholder={running ? RUNNING_PLACEHOLDER : `Tulis pesan untuk ${botName}`}
          onChange={(e) => setDraft(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) {
              e.preventDefault()
              if (running && isSteerKey(e)) steer()
              else send()
            }
          }}
        />
        <div className="composer-actions">
          <KbAttach kb={kb} />
          {running && (
            <>
              <button type="button" className="btn stop" onClick={onStop} disabled={!canStop}>
                <span className="square" aria-hidden="true" />
                Berhenti
              </button>
              <button type="button" className="btn soft" onClick={steer} disabled={!draft.trim()} title={STEER_TIP}>
                Kirim sekarang <kbd>{STEER_KEY}</kbd>
              </button>
            </>
          )}
          <button type="submit" className="btn primary" disabled={!draft.trim()}>
            {running ? (
              <>
                Kirim setelah selesai <kbd>Enter</kbd>
              </>
            ) : (
              'Kirim'
            )}
          </button>
        </div>
      </form>
      {(running || admin) && <p className="composer-note">{running ? RUNNING_HINT : 'Enter untuk kirim, Shift+Enter untuk baris baru.'}</p>}
    </>
  )
}
