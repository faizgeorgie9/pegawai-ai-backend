import { expect, test } from '@playwright/test'
import type { Page } from '@playwright/test'
import { mkdir, writeFile } from 'node:fs/promises'
import path from 'node:path'

/*
 * UI audit: overlaps, card overflow, clipped content and phone tap targets on every screen.
 *
 * The app scrolls inside `.page` (and Aplikasi inside `.apps-scroll`). For the audit those boxes are
 * opened with one injected stylesheet, so a screen is measured and photographed whole instead of one
 * viewport at a time. Everything else (tokens, widths, grid) is the real layout.
 *
 * Run it against the mock server:
 *   UI_AUDIT=1 npx playwright test e2e/ui-audit.spec.ts
 * The screenshots and findings land in docs-kaf/sprint6/ui-audit/<UI_AUDIT_PHASE>/. Set
 * UI_AUDIT_BASE_URL (default: the project baseURL) and UI_AUDIT_PHASE=before|after.
 */

const PHASE = process.env.UI_AUDIT_PHASE ?? 'before'
// Screenshots and findings live beside the sprint's other evidence, at the repository root.
const OUT = path.resolve(process.cwd(), '..', 'docs-kaf', 'sprint6', 'ui-audit', PHASE)
const SIZES = [
  { w: 1440, h: 900 },
  { w: 1024, h: 768 },
  { w: 768, h: 1024 },
  { w: 390, h: 844 },
] as const

type Finding = {
  screen: string
  mode: string
  width: number
  kind: 'overlap' | 'overflow' | 'clipped' | 'spill' | 'ragged' | 'target'
  where: string
  text: string
  detail: string
}

type Screen = {
  name: string
  hash: string
  ready: string
  only?: number // one width only (the phone drawer)
  scenario?: Record<string, string> // reload the app with this mock scenario first
  act?: (page: Page) => Promise<void>
}

const GROUP_ID = '8e3dfdde-4a17-4cde-9876-f4c5cc1b6cff'

const SCREENS: Screen[] = [
  { name: 'beranda', hash: '/', ready: 'Yang perlu Anda kerjakan hari ini.' },
  { name: 'alat-admin', hash: '/alat-admin', ready: 'Alat bantu untuk memeriksa dan menguji pegawai AI' },
  { name: 'grup', hash: '/obrolan/grup', ready: 'Tim Konten Colorbox' },
  { name: 'grup-detail', hash: `/obrolan/grup/${GROUP_ID}`, ready: 'css:.convo-title h2' },
  { name: 'obrolan-pegawai', hash: '/obrolan/pegawai/siti', ready: 'css:h2:text-is("Siti")' },
  { name: 'pelanggan', hash: '/pelanggan', ready: 'Percakapan pelanggan lewat WhatsApp.' },
  { name: 'kanban', hash: '/kanban', ready: 'css:h1:text-is("Tugas")' },
  { name: 'output', hash: '/output', ready: 'Gambar, video, suara, dokumen, dan tabel' },
  { name: 'aplikasi', hash: '/aplikasi', ready: 'Hubungkan aplikasi yang Anda pakai', act: (page) => waitCards(page) },
  {
    name: 'aplikasi-keahlian',
    hash: '/aplikasi',
    ready: 'Hubungkan aplikasi yang Anda pakai',
    act: async (page) => {
      await page.getByRole('tab', { name: 'Kemampuan' }).click()
      await page.locator('.apps-tools-solo').first().waitFor({ timeout: 20_000 })
      await page.locator('.skill-card, .skill-list, .empty-box').first().waitFor({ timeout: 20_000 })
    },
  },
  { name: 'pengetahuan', hash: '/pengetahuan', ready: 'css:h1:text-is("Pengetahuan bisnis")' },
  { name: 'pengaturan-bisnis', hash: '/pengaturan/bisnis', ready: 'Zona waktu' },
  { name: 'pengaturan-profil', hash: '/pengaturan/bisnis', ready: 'Profil Bisnis' },
  { name: 'pengaturan-notifikasi', hash: '/pengaturan/notifikasi', ready: 'Kabar saat pegawai selesai bekerja.' },
  { name: 'pengaturan-akun-ai', hash: '/pengaturan/akun-ai', ready: 'Kunci layanan AI' },
  { name: 'pengaturan-paket', hash: '/pengaturan/paket', ready: 'Paket & pemakaian' },
  { name: 'pengaturan-data', hash: '/pengaturan/data', ready: 'Data & ekspor' },
  { name: 'mulai', hash: '/mulai', ready: 'Siapkan pegawai AI Anda' },
  { name: 'agen', hash: '/agen', ready: 'Siapa yang bekerja untuk Anda' },
  { name: 'agen-baru', hash: '/agen/baru', ready: 'Pegawai AI baru' },
  { name: 'agen-detail', hash: '/agen/rian', ready: 'Penulis naskah dan caption' },
  {
    name: 'agen-pekerjaan',
    hash: '/agen/rian',
    ready: 'Penulis naskah dan caption',
    act: async (page) => {
      await page.getByRole('tab', { name: 'Pekerjaan' }).click()
      await page.waitForTimeout(300)
    },
  },
  {
    name: 'agen-keahlian',
    hash: '/agen/rian',
    ready: 'Penulis naskah dan caption',
    act: async (page) => {
      await page.getByRole('tab', { name: 'Kemampuan' }).click()
      await page.waitForTimeout(300)
    },
  },
  {
    name: 'agen-telegram',
    hash: '/agen/rian',
    ready: 'Penulis naskah dan caption',
    act: async (page) => {
      await page.getByRole('tab', { name: 'Saluran' }).click()
      await page.waitForTimeout(500)
    },
  },
  {
    name: 'agen-whatsapp',
    hash: '/agen/siti',
    ready: 'css:h1:text-is("Siti")',
    act: async (page) => {
      await page.getByRole('tab', { name: 'WhatsApp' }).click()
      await page.waitForTimeout(500)
    },
  },
  {
    name: 'agen-ingatan',
    hash: '/agen/rian',
    ready: 'Penulis naskah dan caption',
    act: async (page) => {
      await page.getByRole('tab', { name: 'Ingatan' }).click()
      await page.waitForTimeout(500)
    },
  },
  // The full admin edit screen (admins keep it now that the technical-detail opt-in is gone).
  { name: 'agen-ubah', hash: '/agen/rian/ubah', ready: 'Ubah Rian' },
  { name: 'kemampuan', hash: '/alat-admin/kemampuan', ready: 'Aplikasi dan kemampuan yang aktif untuk pegawai AI.' },
  { name: 'computer-use', hash: '/alat-admin/komputer', ready: 'Aplikasi dan kemampuan yang aktif untuk pegawai AI.' },
  { name: 'evaluasi', hash: '/alat-admin/uji', ready: 'Jalankan skenario uji' },
  { name: 'aktivitas', hash: '/alat-admin/aktivitas', ready: 'Riwayat perintah dan hasil pegawai AI.' },
  { name: 'marketing', hash: '/marketing', ready: 'Isi formulir singkat' },
  { name: 'layanan-pelanggan', hash: '/alat-admin/cs', ready: 'Coba pertanyaan pelanggan' },
  { name: 'menu-ponsel', hash: '/', ready: 'Yang perlu Anda kerjakan hari ini.', only: 390, act: (page) => openDrawer(page) },
  {
    name: 'panel-tugas',
    hash: '/kanban',
    ready: 'css:h1:text-is("Tugas")',
    act: async (page) => {
      await page.locator('.kb-col:not([hidden]) .kcard .kc-link').first().click()
      await page.locator('.tp').waitFor({ timeout: 10_000 })
      await page.waitForTimeout(400)
    },
  },
  {
    name: 'chat-lampu',
    hash: '/obrolan/pegawai/siti',
    ready: 'css:h2:text-is("Siti")',
    act: async (page) => {
      const box = page.locator('#msg')
      await box.fill('/demo semua')
      await box.press('Enter')
      await page.getByText('Semua contoh hasil sudah siap', { exact: false }).waitFor({ timeout: 25_000 })
      await page.getByRole('button', { name: /^Perbesar gambar:/ }).first().click()
      await page.locator('dialog.lb[open]').waitFor({ timeout: 10_000 })
      await page.waitForTimeout(400)
    },
  },
  {
    name: 'kartu-persetujuan',
    hash: '/obrolan/pegawai/siti',
    ready: 'css:h2:text-is("Siti")',
    act: async (page) => {
      const box = page.locator('#msg')
      await box.fill('/demo posting')
      await box.press('Enter')
      await page.getByText('Draf postingan siap', { exact: false }).waitFor({ timeout: 25_000 })
      // The approval card is read from the session on mount (the existing e2e spec reloads for the same reason).
      await page.reload({ waitUntil: 'domcontentloaded' })
      await page.addStyleTag({ content: EXPAND }).catch(() => {})
      await page.getByRole('group', { name: 'Persetujuan posting Instagram' }).waitFor({ timeout: 30_000 })
      await page.waitForTimeout(400)
    },
  },
]

// The connected state of the apps page: a healthy row, a connected mini card and a platform post list.
const APPS_CONNECTED: Screen = {
  name: 'aplikasi-tersambung',
  hash: '/aplikasi',
  ready: 'Hubungkan aplikasi yang Anda pakai',
  scenario: { gdrive: 'connected', gmail: 'connected', instagram: 'connected', canva: 'connected', youtube: 'connected', posts: 'mixed' },
  act: (page) => waitCards(page),
}

async function waitCards(page: Page) {
  await page.locator('.app-card').first().waitFor({ timeout: 45_000 })
  // the catalog arrives last; hold until the first page of the catalog is painted
  await page.locator('.apps-group .app-mini').first().waitFor({ timeout: 45_000 })
  await page.waitForTimeout(500)
}

async function openDrawer(page: Page) {
  await page.getByRole('button', { name: 'Buka menu' }).click()
  await page.locator('.app[data-drawer] .side').waitFor({ timeout: 5_000 })
  await page.waitForTimeout(350)
}

// Expand the app's own scroll boxes, so the whole screen is one measurable page.
const EXPAND = `
  html, body, .app { height: auto !important; min-height: 100svh !important; overflow: visible !important; }
  .stage, .page, .apps-scroll { overflow: visible !important; height: auto !important; max-height: none !important; flex: none !important; min-height: 0 !important; }
  .page { padding-bottom: 32px !important; }
`

async function measure(page: Page, screen: string, width: number, mode: string): Promise<Finding[]> {
  return page.evaluate(
    ({ screen, width, mode }) => {
      const out: Finding[] = []
      const seen = new Set<string>()
      const add = (kind: Finding['kind'], el: Element, detail: string) => {
        const where = pathOf(el)
        const text = (el.textContent ?? '').replace(/\s+/g, ' ').trim().slice(0, 70)
        const key = `${kind}|${where}|${text}|${detail}`
        if (seen.has(key)) return
        seen.add(key)
        out.push({ screen, mode, width, kind, where, text, detail })
      }
      const pathOf = (el: Element): string => {
        const parts: string[] = []
        let cur: Element | null = el
        for (let i = 0; i < 3 && cur && cur !== document.body; i++) {
          let s = cur.tagName.toLowerCase()
          const cls = (cur.getAttribute('class') ?? '').trim().split(/\s+/).filter(Boolean).slice(0, 2)
          if (cls.length) s += '.' + cls.join('.')
          parts.unshift(s)
          cur = cur.parentElement
        }
        return parts.join(' > ')
      }
      const style = (el: Element) => getComputedStyle(el)
      const rect = (el: Element) => el.getBoundingClientRect()
      const visible = (el: Element) => {
        if (el.closest('[hidden], dialog:not([open]), .sr, .skel, .prep, .scrim, #pa-mock-badge')) return false
        const closed = el.closest('details:not([open])')
        if (closed && el !== closed.querySelector(':scope > summary')) return false
        for (let cur: Element | null = el; cur && cur !== document.body; cur = cur.parentElement) {
          const cs = style(cur)
          if (cs.display === 'none' || cs.visibility === 'hidden' || Number(cs.opacity) < 0.05) return false
        }
        const cv = (el as HTMLElement).checkVisibility?.({ checkOpacity: true, checkVisibilityCSS: true })
        if (cv === false) return false
        const r = rect(el)
        return r.width > 1 && r.height > 1
      }
      // An overlay the page draws on purpose (a menu, a toast, the lightbox) is not a collision. A dialog is a
      // normal surface: only its own absolutely positioned parts are skipped.
      const fixedOrAbsolute = (el: Element) => {
        if (el.closest('.toast,.popmenu,.runs-pop,.scrim,.lb')) return true
        const p = style(el).position
        return p === 'fixed' || p === 'absolute'
      }
      const ownText = (el: Element) => Array.from(el.childNodes).some((n) => n.nodeType === Node.TEXT_NODE && (n.textContent ?? '').trim())
      // A scroll pane between a child and its card is the child's real clip box: what reaches past the pane
      // has been scrolled out of view on purpose, so the card's edge is not cutting it. (Evaluasi keeps its
      // case list scrolling inside the card.)
      const inScrollPane = (el: Element, card: Element) => {
        for (let cur = el.parentElement; cur && cur !== card; cur = cur.parentElement) {
          const s = style(cur)
          if (s.overflowY === 'auto' || s.overflowY === 'scroll' || s.overflowX === 'auto' || s.overflowX === 'scroll') return true
        }
        return false
      }

      const INTERACTIVE = 'a,button,input,select,textarea,summary,[role="button"],[role="tab"],[role="switch"],[role="checkbox"]'
      const TEXTY = 'h1,h2,h3,h4,h5,h6,p,small,dt,dd,li,label,figcaption,time,blockquote,legend'
      const PILL = '.pill,.tab-tag,.nav-badge,[class*="chip"],[class*="badge"]'
      const isCandidate = (el: Element) => {
        const tag = el.tagName.toLowerCase()
        if (tag === 'svg') return !el.closest('svg')?.parentElement || el.parentElement?.tagName.toLowerCase() !== 'svg'
        if (el.matches(INTERACTIVE)) return true
        if (el.matches(PILL)) return true
        if (el.matches(TEXTY)) return ownText(el)
        return false
      }

      // A local scope: the card, row or header the pair must share. Grids and pages are boundaries.
      const SCOPES = [
        '.app-card', '.act-card', '.panel-card', '.kcard', '.rcard', '.task-card', '.skill-card', '.mem-item',
        '.pick-list', '.pick-detail', '.plan', '.tpl', '.set-doc', '.ws-form', '.ws-act', '.ask', '.note-box',
        '.problem-bar', '.empty-box', '.sample-box', '.page-head', '.tp', '.dlg-body', '.dlg-head', '.msg',
        '.composer', '.turn-pair', '.case', '.sched', '.kb-col', '.apps-tools', '.tabs', '.set-row',
        '.kpis > div', '.persona', '.bp-optional', '.plan-grid', '.clear-box', '.onb-card', '.start-card',
        '.choice', '.bar-row', '.set-item', '.stat', '.summary', '.rus-card', '.out-card', '.post-card',
      ].join(',')
      const BOUNDARY = '.page,main,body,.stage,.side,.app,.app-grid,.app-rows,.apps-scroll,.actions,.two,.kpis,.plan-grid,.fields,.fgrid,.table-wrap,table'
      const scopeOf = (el: Element): Element | null => {
        const s = el.closest(SCOPES)
        if (s && !s.matches(BOUNDARY)) return s
        const p = el.parentElement
        if (!p || p.matches(BOUNDARY)) return null
        return p
      }

      const skipPair = (a: Element, b: Element) => {
        if (a.contains(b) || b.contains(a)) return true
        if (fixedOrAbsolute(a) || fixedOrAbsolute(b)) return true
        // a deliberate stack of avatars / overlapping marks
        if (a.closest('.avatar-stack') && b.closest('.avatar-stack')) return true
        if (a.tagName.toLowerCase() === 'svg' && b.tagName.toLowerCase() === 'svg') return true
        return false
      }

      // ---- overlaps between boxes inside one card / row ----
      const candidates: Element[] = []
      for (const el of Array.from(document.querySelectorAll('body *'))) {
        if (!visible(el)) continue
        if (el.closest('svg') && el.tagName.toLowerCase() !== 'svg') continue
        if (!isCandidate(el)) continue
        candidates.push(el)
      }
      const groups = new Map<Element, Element[]>()
      for (const el of candidates) {
        const s = scopeOf(el)
        if (!s) continue
        const g = groups.get(s)
        if (g) g.push(el)
        else groups.set(s, [el])
      }
      for (const [scope, list] of groups) {
        if (list.length < 2) continue
        for (let i = 0; i < list.length; i++) {
          const a = list[i]
          const ra = rect(a)
          for (let j = i + 1; j < list.length; j++) {
            const b = list[j]
            if (skipPair(a, b)) continue
            const rb = rect(b)
            const ix = Math.min(ra.right, rb.right) - Math.max(ra.left, rb.left)
            const iy = Math.min(ra.bottom, rb.bottom) - Math.max(ra.top, rb.top)
            if (ix > 1 && iy > 1) {
              add('overlap', a, `with ${pathOf(b)} (${Math.round(ix)}x${Math.round(iy)} px)`)
            }
          }
        }
      }

      // ---- card and document horizontal overflow ----
      const docOver = document.documentElement.scrollWidth - document.documentElement.clientWidth
      if (docOver > 1) {
        out.push({ screen, mode, width, kind: 'overflow', where: 'document', text: '', detail: `${docOver}px wider than the viewport` })
      }
      const CARDS = '.app-card,.act-card,.panel-card,.kcard,.rcard,.task-card,.skill-card,.mem-item,.plan,.tpl,.set-doc,.ws-form,.ws-act,.ask,.note-box,.problem-bar,.empty-box,.sample-box,.page-head,.pick-list,.pick-detail,.tp,.msg,.set-row,.summary,.out-card,.post-card,.clear-box,.onb-card,.start-card,.choice'
      for (const el of Array.from(document.querySelectorAll(CARDS))) {
        if (!visible(el)) continue
        const cs = style(el)
        const ox = cs.overflowX
        if (ox !== 'auto' && ox !== 'scroll' && el.scrollWidth - el.clientWidth > 1) {
          add('overflow', el, `${el.scrollWidth - el.clientWidth}px wider than the card`)
        }
      }

      // ---- one height per row: cards in the same grid row must line up ----
      const GRIDS = '.app-grid,.app-rows,.actions,.two,.kpis,.fgrid,.bp-fields,.pkg-grid,.scores'
      for (const grid of Array.from(document.querySelectorAll(GRIDS))) {
        if (!visible(grid)) continue
        const rows = new Map<number, Element[]>()
        for (const el of Array.from(grid.children)) {
          if (!visible(el)) continue
          const top = Math.round(rect(el).top)
          const key = [...rows.keys()].find((k) => Math.abs(k - top) <= 2) ?? top
          const row = rows.get(key)
          if (row) row.push(el)
          else rows.set(key, [el])
        }
        for (const row of rows.values()) {
          if (row.length < 2) continue
          const hs = row.map((el) => rect(el).height)
          if (Math.max(...hs) - Math.min(...hs) > 2) {
            add('ragged', row[0], `${Math.round(Math.min(...hs))}-${Math.round(Math.max(...hs))}px tall in one row`)
          }
        }
      }

      // ---- a child that leaves its card's content box (a pill pushed into the action column) ----
      for (const card of Array.from(document.querySelectorAll(CARDS))) {
        if (!visible(card)) continue
        const cs = style(card)
        const cr = rect(card)
        const padL = parseFloat(cs.paddingLeft) || 0
        const padR = parseFloat(cs.paddingRight) || 0
        if (cs.overflow === 'hidden' || cs.overflowX === 'hidden') continue
        for (const child of Array.from(card.querySelectorAll('*'))) {
          if (!visible(child) || fixedOrAbsolute(child) || child.closest('.table-wrap,.kb-table,.apps-cats,.att-table')) continue
          if ((style(child).webkitLineClamp || 'none') !== 'none') continue
          // a table that scrolls sideways inside its own box is not spilling out of the card
          let box: Element | null = child.parentElement
          let scrolls = false
          while (box && box !== card) {
            const ox = style(box).overflowX
            if (ox === 'auto' || ox === 'scroll') { scrolls = true; break }
            box = box.parentElement
          }
          if (scrolls) continue
          const r = rect(child)
          if (r.right - (cr.right - padR) > 2 || (cr.left + padL) - r.left > 2) {
            add('spill', card, `${pathOf(child)} leaves the card's content edge`)
            break
          }
        }
      }

      // ---- clipped content: a child cut by a card's overflow: hidden ----
      for (const el of Array.from(document.querySelectorAll(CARDS))) {
        if (!visible(el)) continue
        const cs = style(el)
        if (cs.overflow !== 'hidden' && cs.overflowY !== 'hidden') continue
        if ((cs.webkitLineClamp || 'none') !== 'none') continue
        const cr = rect(el)
        for (const child of Array.from(el.querySelectorAll('*'))) {
          if (!visible(child) || fixedOrAbsolute(child) || inScrollPane(child, el)) continue
          const ccs = style(child)
          if ((ccs.webkitLineClamp || 'none') !== 'none' || ccs.textOverflow === 'ellipsis') continue
          const r = rect(child)
          if (r.bottom - cr.bottom > 2 || r.right - cr.right > 2) {
            add('clipped', el, `${pathOf(child)} crosses the card edge`)
            break
          }
        }
      }

      // ---- content spilling past the card's box (not its scroll area) ----
      for (const el of Array.from(document.querySelectorAll(CARDS))) {
        if (!visible(el)) continue
        const cs = style(el)
        if (cs.overflow === 'hidden' || cs.overflowY === 'hidden' || cs.overflowX === 'hidden') continue
        const cr = rect(el)
        const padL = parseFloat(cs.paddingLeft) || 0
        const padR = parseFloat(cs.paddingRight) || 0
        for (const child of Array.from(el.children)) {
          if (!visible(child) || fixedOrAbsolute(child)) continue
          const ccs = style(child)
          if (ccs.display === 'contents') continue
          const r = rect(child)
          if (r.left < cr.left + padL - 2 || r.right > cr.right - padR + 2) {
            add('spill', el, `${pathOf(child)} leaves the card edge`)
            break
          }
        }
      }

      // ---- phone tap targets ----
      if (width <= 640) {
        for (const el of Array.from(document.querySelectorAll('body *'))) {
          if (!visible(el)) continue
          if (el.matches('input[type="checkbox"],input[type="radio"]')) continue
          if (!el.matches('button,summary,[role="button"],[role="tab"],[role="switch"],input,select,textarea,a.btn,.nav-link')) continue
          if ((el as HTMLElement).closest('.skip-link,.lb,.popmenu,.runs-pop')) continue
          if (el.matches('[disabled],[aria-disabled="true"]')) continue
          const r = rect(el)
          if (r.height < 40 || r.width < 40) {
            add('target', el, `${Math.round(r.width)}x${Math.round(r.height)} px`)
          }
        }
      }

      return out
    },
    { screen, width, mode },
  )
}

function clean(list: Finding[]): Finding[] {
  // A shorter box fully inside a longer text line is the line box of a wrapped inline label, not a collision.
  return list.filter((f, i) => {
    if (f.kind !== 'overlap') return true
    return !list.some((g, j) => j !== i && g.kind === 'overlap' && g.where === f.where && g.text === f.text && g.detail !== f.detail && g.detail.length < f.detail.length)
  })
}

const BOX = (w: number, h: number) => ({ width: w, height: h })

test.describe('audit UI', () => {
  test.skip(!process.env.UI_AUDIT, 'set UI_AUDIT=1 to run the visual audit (mock server)')

  for (const size of SIZES) {
    test(`layar ${size.w}px`, async ({ page }) => {
      test.setTimeout(25 * 60_000)
      page.setDefaultTimeout(25_000)
      page.setDefaultNavigationTimeout(45_000)
      const base = process.env.UI_AUDIT_BASE_URL
      const findings: Finding[] = []
      await mkdir(path.join(OUT, String(size.w)), { recursive: true })
      await page.setViewportSize(BOX(size.w, size.h))
      await page.goto(base ? `${base}/` : '/')
      await page.locator('h1').first().waitFor({ timeout: 30_000 })
      await page.addStyleTag({ content: EXPAND }).catch(() => {})
      await page.waitForTimeout(400)

      const seen = new Set<string>()
      const only = process.env.UI_AUDIT_ONLY?.split(',').map((x) => x.trim()).filter(Boolean)
      // A hash change occasionally lands while the previous route is still committing; one full reload is the
      // honest retry, and it keeps the audit from reporting "screen did not render" as a UI defect.
      const visit = async (screen: (typeof SCREENS)[number]) => {
        for (let attempt = 0; ; attempt++) {
          try {
            await page.evaluate((h) => (location.hash = h), screen.hash)
            if (screen.ready.startsWith('css:')) await page.locator(screen.ready.slice(4)).first().waitFor({ timeout: 35_000 })
            else await page.getByText(screen.ready, { exact: false }).first().waitFor({ timeout: 35_000 })
            return
          } catch (e) {
            if (attempt > 0) throw e
            await page.reload({ waitUntil: 'domcontentloaded' })
            await page.locator('h1').first().waitFor({ timeout: 30_000 })
            await page.addStyleTag({ content: EXPAND }).catch(() => {})
            await page.waitForTimeout(500)
          }
        }
      }
      for (const screen of SCREENS) {
        if (screen.only && screen.only !== size.w) continue
        if (only?.length && !only.includes(screen.name)) continue
        try {
          await visit(screen)
          await page.waitForTimeout(700)
          if (screen.act) await screen.act(page)
          await page.addStyleTag({ content: EXPAND }).catch(() => {})
          await page.evaluate(() => document.fonts.ready)
          await page.waitForTimeout(250)

          for (const mode of ['light', 'dark'] as const) {
            await page.evaluate((m) => (m === 'dark' ? (document.documentElement.dataset.theme = 'dark') : delete document.documentElement.dataset.theme), mode)
            await page.waitForTimeout(180)
            const found = clean(await measure(page, screen.name, size.w, mode))
            for (const f of found) {
              const k = `${f.screen}|${f.mode}|${f.width}|${f.kind}|${f.where}|${f.text}|${f.detail}`
              if (!seen.has(k)) {
                seen.add(k)
                findings.push(f)
              }
            }
            await page.screenshot({ path: path.join(OUT, String(size.w), `${screen.name}-${mode}.png`), fullPage: true, animations: 'disabled' }).catch(() => {})
          }
          await page.evaluate(() => delete document.documentElement.dataset.theme)
          // close dialogs and the drawer between screens
          await page.keyboard.press('Escape').catch(() => {})
          await page.waitForTimeout(150)
        } catch (e) {
          findings.push({ screen: screen.name, mode: '-', width: size.w, kind: 'clipped', where: 'audit', text: '', detail: `screen did not render: ${(e as Error).message.slice(0, 160)}` })
        }
      }

      // The connected apps state needs its own boot (the scenario is read once).
      try {
        if (only?.length && !only.includes(APPS_CONNECTED.name)) throw new Error('skipped')
        const appsPath = APPS_CONNECTED.hash
        const scenario = JSON.stringify(APPS_CONNECTED.scenario ?? {})
        await page.addInitScript(([raw]) => {
          try {
            const all = JSON.parse(localStorage.getItem('pa.mock') ?? '{}') as Record<string, string>
            localStorage.setItem('pa.mock', JSON.stringify({ ...all, ...(JSON.parse(raw) as Record<string, string>) }))
            localStorage.setItem('pa.mock.latency', '0')
            // The skills tab is remembered per browser; this boot audits the app catalog, so open that tab.
            localStorage.removeItem('pegawai-ai.apps-tab')
          } catch {
            /* storage blocked: the mock keeps its defaults */
          }
        }, [scenario])
        // A relative goto would resolve against the config's baseURL (5210), not the page's own origin.
        const origin = new URL(page.url()).origin
        await page.goto(`${origin}/#${appsPath}`)
        // The last normal screen may already be this same URL (the skills tab), and a same-document hash
        // navigation does not run the init script above; one reload opens the remembered tab cleanly.
        await page.reload({ waitUntil: 'domcontentloaded' })
        await page.addStyleTag({ content: EXPAND }).catch(() => {})
        await waitCards(page)
        await page.waitForTimeout(600)
        for (const mode of ['light', 'dark'] as const) {
          await page.evaluate((m) => (m === 'dark' ? (document.documentElement.dataset.theme = 'dark') : delete document.documentElement.dataset.theme), mode)
          await page.waitForTimeout(180)
          const found = clean(await measure(page, APPS_CONNECTED.name, size.w, mode))
          for (const f of found) {
            const k = `${f.screen}|${f.mode}|${f.width}|${f.kind}|${f.where}|${f.text}|${f.detail}`
            if (!seen.has(k)) {
              seen.add(k)
              findings.push(f)
            }
          }
          await page.screenshot({ path: path.join(OUT, String(size.w), `${APPS_CONNECTED.name}-${mode}.png`), fullPage: true, animations: 'disabled' }).catch(() => {})
        }
        await page.evaluate(() => delete document.documentElement.dataset.theme)
      } catch (e) {
        if ((e as Error).message !== 'skipped') {
          findings.push({ screen: APPS_CONNECTED.name, mode: '-', width: size.w, kind: 'clipped', where: 'audit', text: '', detail: `connected apps did not render: ${(e as Error).message.slice(0, 160)}` })
        }
      }

      const byKind = findings.reduce<Record<string, number>>((m, f) => ((m[f.kind] = (m[f.kind] ?? 0) + 1), m), {})
      const byScreen = findings.reduce<Record<string, number>>((m, f) => ((m[f.screen] = (m[f.screen] ?? 0) + 1), m), {})
      console.log(`\n[ui-audit ${size.w}px ${PHASE}] ${findings.length} findings`, byKind)
      for (const [name, n] of Object.entries(byScreen)) console.log(`  ${name}: ${n}`)
      for (const f of findings.slice(0, 60)) {
        console.log(`  - ${f.screen} ${f.mode} ${f.kind}: ${f.where} "${f.text}" — ${f.detail}`)
      }
      await writeFile(
        path.join(OUT, `findings-${PHASE}-${size.w}.json`),
        JSON.stringify({ phase: PHASE, width: size.w, total: findings.length, byKind, byScreen, findings }, null, 2),
        'utf8',
      )
      await expect(findings, readable(findings)).toEqual([])
    })
  }
})

function readable(findings: Finding[]): string {
  if (!findings.length) return 'clean'
  return [
    `${findings.length} temuan UI:`,
    ...findings.map((f) => `${f.screen} @${f.width} ${f.mode} [${f.kind}] ${f.where} "${f.text}" — ${f.detail}`),
  ].join('\n')
}
