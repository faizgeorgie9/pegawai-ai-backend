import { asStr, newKey } from './bff'
import type { Raw, ToolChip } from './bff'

// Tool events from the run stream (`tool`: tool.started / tool.completed) folded into a list of steps.
const isEnd = (ev: string) => /complet|finish|done|end|result|error|fail/.test(ev)

export function applyTool(tools: ToolChip[], d: Raw): ToolChip[] {
  const tool = asStr(d.tool, 'tool')
  const ev = asStr(d.event).toLowerCase()
  const bad = Boolean(d.error) || /error|fail/.test(ev)
  const preview = asStr(d.preview) || undefined
  if (!isEnd(ev)) return [...tools, { id: newKey('t'), tool, preview, status: 'run' }]
  const i = tools.map((t) => t.tool === tool && t.status === 'run').lastIndexOf(true)
  const status = bad ? 'bad' : 'done'
  if (i < 0) return [...tools, { id: newKey('t'), tool, preview, status }]
  return tools.map((t, n) => (n === i ? { ...t, status, preview: preview ?? t.preview } : t))
}

export const toolsFrom = (x: unknown): ToolChip[] | undefined =>
  Array.isArray(x)
    ? (x as Raw[])
        .filter((r) => !r.type || String(r.type).startsWith('tool.')) // stored rows: {type, payload}; live ones are already flat
        .reduce<ToolChip[]>((acc, r) => applyTool(acc, r.type ? { ...(r.payload as Raw), event: r.type } : r), [])
    : undefined

// A run that ended: nothing is still "running".
export const settle = (tools: ToolChip[]): ToolChip[] => (tools.some((t) => t.status === 'run') ? tools.map((t) => (t.status === 'run' ? { ...t, status: 'done' as const } : t)) : tools)

// The one place that turns an engine tool name (session_search, read_file...) into words for the user.
// shortcut: pattern list, add a line when the engine ships a new tool; unknown names fall back to a readable form of the name.
const LABELS: [RegExp, string][] = [
  // Names the engine/MCP server ships as one flat word: list them before the generic families below.
  [/^kb_add_note/, 'Menyimpan catatan ke Pengetahuan'],
  [/^kb_/, 'Membaca Pengetahuan'],
  [/^knowledge/, 'Membaca Pengetahuan'],
  [/^task_complete/, 'Menyelesaikan tugas'],
  [/^task_cancel/, 'Membatalkan tugas'],
  [/^task_list/, 'Melihat daftar tugas'],
  [/^task_ask_user/, 'Bertanya kepada Anda'],
  [/^gmail_search/, 'Mencari email'],
  [/^gmail_create_draft/, 'Membuat draf email'],
  [/^gmail_send/, 'Mengirim email'],
  [/^drive_search/, 'Mencari di Drive'],
  [/^drive_read/, 'Membaca berkas Drive'],
  [/^drive_create/, 'Membuat berkas Drive'],
  [/^ping/, 'Memeriksa sambungan'],
  [/^tool_describe/, 'Membuka panduan'],
  [/^tool_search/, 'Mencari alat'],
  [/^tool_call/, 'Memakai kemampuan'],
  [/^manage_connections/, 'Mengatur aplikasi tersambung'],
  [/^skills?_/, 'Membaca panduan'],
  [/^session_search/, 'Mencari obrolan lama'],
  [/^web/, 'Mencari di web'],
  [/^(browser|navigate)/, 'Membuka halaman web'],
  [/^(read_file|file_read|search_files|list_files|grep|glob)/, 'Membaca berkas'],
  [/^(write_file|patch|edit_file|file_write)/, 'Menulis berkas'],
  [/^(terminal|shell|bash|execute|process)/, 'Menjalankan perintah'],
  [/^(code_exec|python)/, 'Menjalankan kode'],
  [/^memory/, 'Memakai ingatan'],
  [/^vision/, 'Melihat gambar'],
  [/^image_gen/, 'Membuat gambar'],
  [/^todo/, 'Menyusun langkah'],
  [/^clarify/, 'Bertanya kepada Anda'],
  [/^(delegate|delegation)/, 'Membagi tugas'],
  [/^(cron|schedule)/, 'Mengatur jadwal'],
  [/^kanban/, 'Mengelola tugas'],
  [/^(drive|gdrive|gmail|notion|connection)/, 'Memakai aplikasi tersambung'],
]
const bareName = (tool: string) => tool.replace(/^mcp__[a-z0-9]+__/i, '') // mcp__pegawai__kb_add_note → kb_add_note

// One picture per family of steps for the folded line in chat; anything else is a generic "work" mark.
const ICONS: [RegExp, string][] = [
  [/^(kb_|knowledge|skills?_|tool_describe|memory)/, 'M4 19.5A2.5 2.5 0 0 1 6.5 17H20V3H6.5A2.5 2.5 0 0 0 4 5.5zM4 19.5A2.5 2.5 0 0 0 6.5 22H20v-5'],
  [/^gmail/, 'M3 6h18v12H3zM3 7l9 6 9-6'],
  [/^(web|browser|navigate|session_search|tool_search)/, 'M11 18a7 7 0 1 0 0-14 7 7 0 0 0 0 14zM16 16l5 5'],
  [/^(drive|gdrive|read_file|file_read|search_files|list_files|write_file|patch|edit_file|file_write)/, 'M6 3h8l4 4v14H6zM14 3v4h4'],
  [/^(vision|image_gen)/, 'M4 5h16v14H4zM4 16l5-5 4 4 3-3 4 4M9 9h.01'],
  [/^(task_|todo|kanban|cron|schedule|delegat)/, 'M9 6h11M9 12h11M9 18h11M4 6h.01M4 12h.01M4 18h.01'],
]
const WORK_ICON = 'M13 3 5 14h6l-1 7 8-11h-6z'
export const toolIcon = (tool: string): string => ICONS.find(([re]) => re.test(bareName(tool)))?.[1] ?? WORK_ICON

export const toolLabel = (tool: string): string => {
  const t = bareName(tool)
  const hit = LABELS.find(([re]) => re.test(t))?.[1]
  if (hit) return hit
  const words = t.replace(/[_.-]+/g, ' ').trim()
  return words ? words.charAt(0).toUpperCase() + words.slice(1) : 'Langkah kerja'
}
