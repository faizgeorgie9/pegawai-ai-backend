import { useData } from './data'
import { useTabIndicator } from './motion'
import { botPath } from './router'
import type { Route } from './router'
import { ChatLayout, GroupLayout } from './ChatLayout'
import './chat.css'

// One door for both conversations: the employee chat and the group chat are two tabs of the same page.
// #/chat and #/grup still open it, so a stored link keeps working.
type ObrolanRoute = Extract<Route, { name: 'bot' } | { name: 'chat' } | { name: 'grup' } | { name: 'grup-list' }>

const lastId = (key: string) => {
  try {
    return localStorage.getItem(key) ?? ''
  } catch {
    return ''
  }
}

export default function Obrolan({ route }: { route: ObrolanRoute }) {
  const { bots, groups } = useData()
  const grup = route.name === 'grup' || route.name === 'grup-list'
  const current = route.name === 'bot' ? route.id : route.name === 'grup' ? route.id : ''
  const { track, ind } = useTabIndicator(grup ? 1 : 0)
  // A new conversation with the employee last used (or the first); never a stored session, so it starts empty.
  const freshBot = bots.find((b) => b.id === lastId('pa.lastBot')) ?? bots[0]

  return (
    <div className="obrolan">
      <header className="obrolan-head">
        <div>
          <h1>Obrolan</h1>
          <p className="quiet">Bicara dengan pegawai AI, satu per satu atau bersama dalam grup.</p>
        </div>
        {/* The group tab's own "Grup baru" sits in the rail, next to the list it adds to. */}
        <div className="head-actions">
          {!grup && freshBot && (
            <a className="btn primary" href={'#' + botPath(freshBot.id)}>
              Obrolan baru
            </a>
          )}
        </div>
      </header>
      <div className="obrolan-tabs tab-track" role="tablist" aria-label="Jenis obrolan" ref={track}>
        <span className="tab-ind" ref={ind} aria-hidden="true" />
        <a role="tab" aria-selected={!grup} href="#/obrolan">
          Pegawai
          {bots.length > 0 && <span className="quiet num">{bots.length}</span>}
        </a>
        <a role="tab" aria-selected={grup} href="#/obrolan/grup">
          Grup
          {groups.length > 0 && <span className="quiet num">{groups.length}</span>}
        </a>
      </div>
      {/* The tab keeps the open employee or group; the address is the state. */}
      <div className="obrolan-body">
        {grup ? (
          <GroupLayout groupId={current || undefined} />
        ) : (
          <ChatLayout botId={current || undefined} sid={route.name === 'bot' ? route.sid : undefined} />
        )}
      </div>
    </div>
  )
}
