// Typed client for the BFF contract (docs/bff-spec.md section 5). Every call goes to /bff/api/...; the Vite proxy
// adds the shared key, so browser code never holds a key or a Hermes URL. Response shapes are read defensively
// (the BFF is built in parallel): the normalisers below are the one place that knows about alternative field names.

import { toRunResult } from './results'
import type { RunResult } from './results'

const BASE = '/bff/api'

export class ApiError extends Error {
  status: number
  upgrade: boolean
  constructor(message: string, status = 0, upgrade = false) {
    super(message)
    this.status = status
    this.upgrade = upgrade
  }
}

function fallbackMessage(status: number): string {
  if (status === 401) return 'Sesi Anda berakhir, silakan masuk lagi.'
  if (status === 402) return 'Batas paket Anda tercapai.'
  if (status === 404) return 'Data tidak ditemukan. Mungkin sudah dihapus.'
  if (status === 409) return 'Permintaan bentrok dengan keadaan saat ini. Coba lagi.'
  if (status === 429) return 'Terlalu banyak tugas berjalan, coba sebentar lagi.'
  if (status >= 500) return 'Layanan belum bisa dihubungi. Coba lagi sebentar lagi.'
  return `Permintaan gagal (kode ${status}).`
}

// ---- session ----
// A token the BFF rejects ends the session wherever the call was made; the app listens once and returns to login.
const sessionEnded = new Set<() => void>()
const AUTH_ENTRY: Record<string, true> = { '/auth/login': true, '/auth/register': true, '/auth/logout': true }

export function onSessionEnd(fn: () => void): () => void {
  sessionEnded.add(fn)
  return () => void sessionEnded.delete(fn)
}

// Only when this browser still holds the token the rejected request used: a late reply after logout must
// not revive the expired-session notice.
function endSession(token: string) {
  if (!token) return
  try {
    if (localStorage.getItem('pegawai_ai_token') === token) sessionEnded.forEach((fn) => fn())
  } catch {
    /* private mode: nothing to end */
  }
}

function sessionToken(): string {
  try {
    return localStorage.getItem('pegawai_ai_token') ?? ''
  } catch {
    return '' // private mode: send the request without a token
  }
}

// Downloads keep the token out of the URL (a link would leak it into history and proxy logs).
async function blobFetch(path: string, notFound: string): Promise<Blob> {
  // Dev only: sample files live in memory (src/mock-assets.ts), never in the repository.
  if (import.meta.env.VITE_MOCK_API === '1' && path.startsWith('/artifacts/mock-')) return (await import('./mock-api')).mockBlob(path)
  const token = sessionToken()
  let res: Response
  try {
    res = await fetch(BASE + path, { headers: token ? { Authorization: `Bearer ${token}` } : undefined })
  } catch {
    throw new ApiError('Layanan belum bisa dihubungi. Coba lagi sebentar lagi.')
  }
  if (res.status === 401) endSession(token)
  // 403 on a file that exists but belongs to someone else reads the same as gone: never confirm that another user owns it.
  if (!res.ok) throw new ApiError(res.status === 404 || res.status === 403 ? notFound : fallbackMessage(res.status), res.status)
  return res.blob()
}

// Dev only: `npm run dev:mock` answers the endpoints the BFF does not have yet and decorates real replies.
// Production builds fold the condition to false at compile time, so the import (and mock-api.ts) is dropped.
async function call<T>(method: string, path: string, body?: unknown, signal?: AbortSignal): Promise<T> {
  if (import.meta.env.VITE_MOCK_API === '1') {
    const { mockIntercept } = await import('./mock-api')
    return mockIntercept<T>(method, path, body, () => realCall<T>(method, path, body, signal))
  }
  return realCall<T>(method, path, body, signal)
}

async function realCall<T>(method: string, path: string, body?: unknown, signal?: AbortSignal): Promise<T> {
  const token = sessionToken()
  let res: Response
  try {
    const headers: Record<string, string> = {}
    if (body !== undefined && !(body instanceof FormData)) {
      headers['Content-Type'] = 'application/json'
    }
    if (token) {
      headers['Authorization'] = `Bearer ${token}`
    }
    res = await fetch(BASE + path, {
      method,
      signal,
      headers: Object.keys(headers).length > 0 ? headers : undefined,
      body: body === undefined ? undefined : body instanceof FormData ? body : JSON.stringify(body),
    })
  } catch (e) {
    if (signal?.aborted) throw e
    throw new ApiError('Layanan belum bisa dihubungi. Coba lagi sebentar lagi.')
  }
  if (!res.ok) {
    let j: Record<string, unknown> = {}
    try {
      j = (await res.json()) as Record<string, unknown>
    } catch {
      /* empty or non-JSON error body */
    }
    const msg = typeof j.error === 'string' && j.error ? j.error : fallbackMessage(res.status)
    if (res.status === 401 && !AUTH_ENTRY[path]) endSession(token)
    // 402 = a plan limit reached (allowance spent, or seats full). The message says which; the app
    // offers "Ajukan naik paket" to Pengaturan > Paket & pemakaian.
    throw new ApiError(msg, res.status, j.upgrade === true)
  }
  if (res.status === 204) return undefined as T
  try {
    return (await res.json()) as T
  } catch {
    return undefined as T
  }
}

export const isAbort = (e: unknown) => e instanceof DOMException && e.name === 'AbortError'
export const errText = (e: unknown) => (e instanceof ApiError ? e.message : 'Terjadi kesalahan yang tidak dikenal.')

// shortcut: untyped wire objects, normalised right below; tighten once the BFF publishes a schema
// eslint-disable-next-line @typescript-eslint/no-explicit-any
export type Raw = Record<string, any>
export const asNum = (x: unknown, d = 0) => (x !== null && x !== '' && x !== undefined && Number.isFinite(Number(x)) ? Number(x) : d)
export const asStr = (x: unknown, d = '') => (typeof x === 'string' ? x : x == null ? d : String(x))
const list = (x: unknown): Raw[] => (Array.isArray(x) ? x : Array.isArray((x as Raw)?.data) ? (x as Raw).data : Array.isArray((x as Raw)?.items) ? (x as Raw).items : [])
const epoch = (x: unknown): number => {
  if (typeof x === 'number') return x > 1e12 ? x / 1000 : x
  const t = Date.parse(asStr(x))
  return Number.isNaN(t) ? 0 : t / 1000
}

// ---- types ----
export type BotStatus = 'idle' | 'working' | 'discussing'
export interface Bot {
  id: string
  name: string
  role: string
  team: string
  color: string
  builtin: boolean
  status: BotStatus
  activity: string
  about: string
  createdAt: number // epoch seconds, 0 when unknown
  deleteError: string // set when the background removal of the profile failed, else ''
  model: string // '' = follow the default
  provider: string
  effort: string // reasoning_effort, '' = follow the default
  channels?: { whatsapp: boolean } // K2; tidak ada = BFF belum mengirim, layar memakai isCsBot()
  template_code: string // K8: package code ("CS-01") for an employee made from a package, else ''
}
export interface BotDetail extends Bot {
  persona: string
  template: string
}
export interface Toolset {
  name: string
  label: string
  description: string
  tools: string[]
  enabled: boolean
}
export interface BotTools {
  bot_id: string
  name: string
  ok: boolean
  toolsets: Toolset[]
}
export interface ToolsInfo {
  deny: string[]
  bots: BotTools[]
}
export interface Settings {
  company_name: string
  language: string
  timezone: string
  notify: { done: boolean; failed: boolean; input: boolean }
}
// One model as the BFF describes it: the real id formatted for the owner, its internal tier, and plan access.
export type ModelTier = 'fast' | 'balanced' | 'advanced'
export interface ModelInfo {
  id: string
  key: string // "provider|model", the value every picker stores
  name: string
  tier: ModelTier
  allowed: boolean
  locked_reason: string // '' when allowed, else "Tersedia di paket Pro"
}
export interface ModelOption {
  provider: string // the route actually called ("opencode-zen"), never shown to the owner
  brand: string // "DeepSeek", "Gemini", "Claude", "GPT"
  logo: string // asset key for the brand mark: "deepseek" | "gemini" | "claude" | "gpt"
  model: string
  key: string // "provider|model"
  name: string // formatted from the real id, e.g. "Claude Sonnet 5.5"
  tier: ModelTier // internal only: plan access and which three cards are recommended
  allowed: boolean
  locked_reason: string
}
export interface ModelBrand {
  brand: string
  logo: string
  recommended: ModelOption[] // three cards, cheapest first, never labelled by tier
  models: ModelOption[] // every chat model of the brand, newest first
}
export interface ModelChoices {
  models: ModelOption[]
  brands: ModelBrand[]
  // "provider|model" key a new employee starts on: the installation default when the plan covers it, else the
  // cheapest model the plan covers; '' when none is covered.
  default_model: string
}
export interface ModelCatalog {
  default: { model: string | null; provider: string | null; reasoning_effort?: string | null }
  install_default?: { model: string | null; provider: string | null } // the model this installation is configured with
  plan?: { id: string; name: string; allowed_tiers: ModelTier[]; default_model: string | null }
  default_model?: string | null
  models?: ModelOption[]
  brands?: ModelBrand[]
  providers: {
    slug: string
    name: string // the brand the owner reads: "Claude (Anthropic)", "OpenCode Go"
    models: string[]
    own?: boolean // true when the provider comes from the user's own key (contract gap G7)
    models_info?: ModelInfo[]
  }[]
}
export interface KnowledgeInfo {
  retention_days: number
  docs: { id: string; title: string; workflow: string; version: string | null; date: string | null; files: { name: string; title: string }[] }[]
}
// One colour of a catalog product (GET /products/search). The BFF searches whole English words, max 20 rows.
export interface CatalogProduct {
  id: number
  category: string
  name: string
  price: number
  price_original: number | null
  colors: string[]
  sizes: string[]
  url: string
}
// Knowledge Base item (a file or link the user added; the BFF extracts the text and keeps it per user).
export interface KbItem {
  id: string | null // null: a link that could not even be stored (e.g. the Knowledge Base is full)
  kind: 'file' | 'gdrive' | 'url'
  name: string
  source: string | null
  status: 'processing' | 'ready' | 'failed'
  error: string | null
  size_bytes: number | null
  chars: number | null
  created_at: string | null
  refreshable?: boolean // imported through a connection (Drive): can be fetched again
  has_file?: boolean // the original upload was kept (uploads from 17 Nov 2026 on): it can be opened and downloaded
}
// Connections (Google Drive, Gmail). not_configured: the administrator has not set up the app yet.
// A risky agent action that waits for the user (BFF: bff/actions.py). source says where the agent asked, when known.
export interface PendingAction {
  id: string
  short_id: string
  kind: string
  summary: string
  payload: { link?: string; preview?: string; [k: string]: unknown }
  status: 'pending' | 'approved' | 'rejected' | 'done' | 'failed' | 'expired'
  result: string | null
  source: { bot_id?: string; run_id?: string; session_id?: string | null; group_id?: string | null } | null
  created_at: string
  decided_at: string | null
}
export type ConnProvider = 'gdrive' | 'gmail' | 'instagram' | 'canva' | 'youtube' | 'tiktok'
export interface Connection {
  provider: ConnProvider
  name: string
  status: 'not_configured' | 'disconnected' | 'connected' | 'reconnect' | 'broken' | 'needs_scope' // broken: connected, but the last check at the provider failed; needs_scope: works, but lacks a newer permission
  reason?: string // broken / needs_scope: friendly sentence for the user
  needs?: 'reconnect' | 'admin' | 'retry' // broken: who can fix it
  account: string | null
  account_type?: 'BUSINESS' | 'CREATOR' | 'PERSONAL' // Instagram only; the BFF sends account as an object there
  connected_at: string | null
  redirect_uri: string // what the administrator registers at the provider
  setup: { env: string; label: string; filled: boolean }[] // which admin values are filled (never the values)
}
// A file or page the user can pick from Drive.
export interface PickItem {
  id: string
  name: string
  type: string | null
  modified: string | null
  size: number | null
}
export interface PickPage {
  items: PickItem[]
  next: string | null
}
export interface ImportResult {
  id: string | null
  name: string
  status: 'ready' | 'failed' | 'processing'
  error?: string | null
}
export interface WhatsAppStatus {
  channel: string
  status: string
  mode: string
  webhook_url: string
  webhook_verify_token_configured: boolean
  api_token_configured: boolean
  primary_agent: { id: string; name: string; role: string }
  escalation_agent: { id: string; name: string; role: string }
  total_messages_processed: number
  last_activity: string | null
  number?: string
  eligible_bot_ids?: string[]
  agents?: { bot_id: string; role: 'primary' | 'escalation' }[]
  error?: string
}
export interface WhatsAppMessage {
  id: string
  sender: string
  customer_name: string
  direction: 'inbound' | 'outbound'
  message: string
  bot_id: string
  status: string
  response_text: string | null
  metadata: Record<string, unknown>
  created_at: string | null
}
export interface WhatsAppSimulateResult {
  id: string
  sender: string
  customer_name: string
  routed_bot: string
  bot_name: string
  bot_role: string
  intent: string
  priority: string
  status: string
  message: string
  reply: string
  created_at: string
}
export interface ToolsIntegrationsResult {
  tools: {
    id: string
    name: string
    category: string
    type: string
    configured: boolean
    status: string
    account?: string | null
    redirect_uri?: string
    webhook_url?: string
    waiting?: boolean
  }[]
}
export interface TemplateSkill {
  name: string
  title: string
  description: string
}
export interface TemplateField {
  key: string
  label: string
  help: string
  default: string
}
export interface TemplateSchedule {
  id: string
  title: string
  when: string
}
export interface Template {
  id: string
  kind: 'builtin' | 'package'
  name: string
  role: string
  team: string
  color: string
  description: string
  // Karyawan-AI package fields; empty for a builtin template and for a BFF that predates the package list.
  code: string
  division: { id: string; name: string } | null
  title: string
  summary: string
  // The human name the hire is prefilled with (the first one this workspace does not already use), and the
  // alternates behind it. Empty for a BFF that predates them, where the owner types a name themselves.
  default_name: string
  name_alternates: string[]
  skills: TemplateSkill[]
  fields: TemplateField[]
  channels: string[]
  schedules: TemplateSchedule[]
  approvals: string[]
  human_only: string[]
  knowledge: { allowed: string[]; denied: string[] }
  model_tier: string
  tools_unavailable: string[]
}
// One business sector onboarding offers (templates/karyawan-ai/industry_mapping.json, schema 1.1.0: 22 today).
// Role lists hold package codes; every code here is hireable, so the screen never shows a dead row.
export interface SectorRoleGroups {
  sangat_relevan: string[]
  relevan: string[]
  opsional: string[]
}
export interface Sector {
  id: string
  name_id: string
  example_needs_id: string
  special_boundary_id: string
  onboarding_auto_select_roles: string[]
  template_relevance: SectorRoleGroups
}
// Profil Bisnis (K8): filled once per account, read by every package employee.
export interface BusinessProfileField {
  key: string
  label: string
  help: string
  required: boolean
  default: string
}
export interface BusinessProfile {
  values: Record<string, string>
  fields: BusinessProfileField[]
  complete: boolean
}
// Exact USD amount as the BFF formats it: `usd` is the exact decimal string, `label` the rounded text to show ("$0.50", "< $0.01").
export interface Money {
  usd: string
  label: string
}
export type LimitState = 'normal' | 'warning' | 'exceeded'
// Why a cost is an estimate ("perkiraan"): unverified_price, model_not_recorded or no_price, with the models involved.
export interface EstimateReason {
  code: 'unverified_price' | 'model_not_recorded' | 'no_price'
  models: string[]
}
// The limit part of a usage view. limit/remaining/percent are null when the plan has no USD limit.
export interface LimitInfo {
  cost: Money
  limit: Money | null
  remaining: Money | null
  percent: number | null
  state: LimitState
  basis: 'measured' | 'estimated'
}
// null means "no limit" (shown as "Tanpa batas")
export interface Limits {
  monthly_usd: Money | null
  group_send_token_budget: number | null
  max_bots: number
  max_groups: number
  max_concurrent_runs: number
}
export interface Plan extends Limits {
  id: string
  name: string
  price: string
  max_seats: number
}
export interface Me {
  plan: { id: string; name: string }
  limits: Limits & { max_seats: number; allowed_model_tiers?: string[]; storage_quota_bytes?: number }
  usage: { tokens_month: number; bots: number; groups: number; active_runs: number; members: number; period_end: string; storage: Storage | null } & LimitInfo
  user: { id: string; name: string; email: string; role: string; can_manage: boolean; workspace_id: string | null; workspace_name: string; colorbox: boolean; platform_admin: boolean }
  seats: Seats
}
// Files a workspace keeps on the server (knowledge documents + work results) against the plan's allowance.
export interface Storage {
  used_bytes: number
  quota_bytes: number
  percent: number
}
// Plans have seats: a workspace may hold `max` active people. `contact` is shown when it is full.
export interface Seats {
  used: number
  max: number
  plan: string
  contact: string
  full: boolean
}
// ---- package requests ("Permintaan paket") ----
// An owner asks for a package; the platform team (config.PLATFORM_ADMIN_EMAILS) approves or rejects it.
// A downgrade carries the release it first made room with, applied only on approval.
export type PlanRequestStatus = 'pending' | 'approved' | 'rejected' | 'cancelled'
export interface PlanRef {
  id: string
  name: string
}
export interface ReleasedItem {
  id: string
  name: string
}
export interface PlanRelease {
  bots: ReleasedItem[]
  groups: ReleasedItem[]
  members: ReleasedItem[]
}
export interface PlanRequest {
  id: string
  status: PlanRequestStatus
  status_label: string
  from: PlanRef
  to: PlanRef
  created_at: string | null
  decided_at: string | null
  note: string
  release: PlanRelease
  business: string
}
export interface PlanNeed {
  used: number
  limit: number
  release: number
}
export interface PlanChoice {
  id: string
  name: string
  role?: string
  email?: string
}
export interface PlanOptions {
  plan: PlanRef
  plans: Plan[]
  usage: { bots: number; groups: number; members: number }
  items: { bots: PlanChoice[]; groups: PlanChoice[]; members: PlanChoice[] }
  pending: PlanRequest | null
  requests: PlanRequest[]
  contact: string
}
export interface ArchivedView {
  plan: PlanRef
  usage: { bots: number; groups: number; members: number }
  limits: { bots: number; groups: number; members: number }
  can: { bots: boolean; groups: boolean; members: boolean }
  bots: (ReleasedItem & { role: string; archived_at: string | null })[]
  groups: (ReleasedItem & { archived_at: string | null })[]
  members: (ReleasedItem & { email: string })[]
}
export interface WorkspaceMember {
  id: string
  name: string
  email: string
  role: string
  role_label: 'Pemilik' | 'Admin' | 'Karyawan'
  is_owner: boolean
  is_active: boolean
  must_change_password: boolean
  created_at: string | null
}
export interface WorkspaceInfo {
  workspace: { id: string | null; name: string }
  members: WorkspaceMember[]
  seats: Seats
}
// An invite link: one email, one role, single use, seven days. Pending invites hold a seat.
export type InviteStatus = 'waiting' | 'joined' | 'expired' | 'cancelled'
export interface WorkspaceInvite {
  id: string
  email: string
  role: string
  role_label: 'Pemilik' | 'Admin' | 'Karyawan'
  status: InviteStatus
  status_label: string
  created_at: string | null
  expires_at: string | null
  joined_name: string
  joined_email: string
  joined_at: string | null
}
// What #/undangan/<token> asks the public endpoint before signing in.
export interface InvitePreview {
  ok: boolean
  reason?: string
  message?: string
  invitation?: {
    business: string
    email: string
    role: string
    role_label: string
    expires_at: string | null
    email_taken: boolean
  }
}
export interface Group {
  id: string
  name: string
  members: string[]
  humans: { id: string; name: string; role_label: string }[]
  mention_only: boolean
  running: boolean
}
export interface GroupMsg {
  id: string
  group_id: string
  role: 'user' | 'bot' | 'system'
  bot_id: string
  text: string
  run_id: string
  created_at: number
  sender?: string // the person who wrote a human message (groups can hold colleagues, not only the owner)
  plan?: ContentPlan // the message ends with a valid content plan (the BFF validated it): shown as an approval card
  task?: { id: string; title: string } // the agent's run made or worked on this task (chip "Tugas: ..." to the board)
  to_bot_ids?: string[] // K4; undefined = BFF belum mengirim (layar menebak dari @nama seperti sekarang), [] = tidak ada tujuan
}
export interface PlanDay {
  date: string // YYYY-MM-DD
  theme: string
  products: string[]
  brief: string
  time: string // HH:MM
}
export interface ContentPlan {
  title: string
  days: PlanDay[]
  task_id: string | null // the plan's task on the board (null until there is one)
  state: 'pending' | 'approved' | 'cancelled' | 'replaced'
}
// Papan Tugas (GET /tasks/board): tasks in four columns (Arsip view: one column). `primary` and `more` are the actions the card offers;
// an action id is an API verb (start, stop, approve, cancel, retry, archive, restore) or, for open / edit / chat, something the screen does itself.
export type TaskColumnId = 'queue' | 'running' | 'needs_you' | 'done' | 'archived'
export interface TaskAction {
  id: string
  label: string
  confirm: string // '' when no confirmation is needed
}
export interface TaskCard {
  id: string
  title: string
  column: TaskColumnId
  status: string // internal (todo, scheduled, ready, running, blocked, review, done, archived): admin mode only
  kind: 'task' | 'plan'
  priority: number
  assignee: { kind: 'bot' | 'group'; id: string; name: string; color: string } | null
  parent: { id: string; title: string } | null
  scheduled_at: number // epoch seconds, 0 when none
  block_kind: string
  outcome: 'ok' | 'failed' | 'cancelled' | null
  line: string // one plain sentence about where the task stands
  cost: Money | null
  estimated: boolean
  link: string // app route of the chat or team behind the task, '' when none
  children_done: number
  children_total: number
  primary: TaskAction | null
  more: TaskAction[]
}
export interface TaskComment {
  id: string
  author: 'user' | 'bot' | 'system'
  bot_id: string
  text: string
  at: number
}
export interface TaskEvent {
  kind: string
  at: number
  from: string
  to: string
}
export interface TaskDetail extends TaskCard {
  body: string
  result: string
  attempts: number
  source: string
  editable: boolean
  comments: TaskComment[]
  events: TaskEvent[]
  runs: { id: string; status: string; at: number; cost: Money | null }[]
  children: TaskCard[]
  attachments: Attachment[] // [] when the BFF does not send them yet (contract gap G3)
}
export interface TaskBoard {
  columns: { id: TaskColumnId; label: string; hint: string; total: number; cards: TaskCard[] }[]
}
export interface TaskFilter {
  agent?: string
  group?: string
  archived?: boolean
}
export interface TaskInput {
  title: string
  body?: string
  assignee_bot?: string
  assignee_group?: string
  scheduled_at?: string | null // ISO time with zone
  priority?: 0 | 1
}
export interface Schedule {
  id: string
  title: string
  status: 'active' | 'paused'
  target: string // agent or group name
  bot_id: string
  group_id: string
  prompt: string
  days: number[] // 0 = Monday
  time: string
  timezone: string
  next_at: number // 0 when none
}
export interface ScheduleInput {
  title: string
  prompt: string
  days: number[]
  time: string
  bot_id?: string
  group_id?: string
}
export interface Thought {
  run_id: string
  bot_id: string
  status: string
  created_at: number
  seconds?: number
  reasoning: string
}
export interface Usage {
  total: { input: number; output: number; cache_read: number; total: number; runs: number }
  by_bot: { bot_id: string; name: string; input: number; output: number; total: number; runs: number; cost: Money; estimated: boolean }[]
  turns: { run_id: string; bot_id: string; created_at: number; input: number; output: number; total: number; status: string; cost: Money; estimated: boolean }[]
  cost: Money
  basis: 'measured' | 'estimated'
  estimate_reasons: EstimateReason[]
  month: LimitInfo
}
export interface BotUsage {
  bot_id: string
  name: string
  input: number
  output: number
  total: number
  runs: number
  cost: Money
  estimated: boolean
}
interface Slice {
  cost: Money
  tokens: number
  runs: number
}
// GET /usage without a scope: this month's USD view of the account.
export interface MonthUsage extends LimitInfo {
  currency: 'USD'
  period: { start: string; end: string; timezone: string }
  updated_at: string
  tokens: { input: number; output: number; cache_read: number; total: number; runs: number }
  unpriced_tokens: number
  estimate_reasons: EstimateReason[]
  by_agent: (Slice & { bot_id: string; name: string; estimated: boolean })[]
  by_model: (Slice & { provider: string; model: string; estimated: boolean; priced: boolean })[]
  by_day: (Slice & { day: string })[]
}
export type Scope = { session_id: string; group_id?: undefined } | { group_id: string; session_id?: undefined }
export interface RunInfo {
  id: string
  bot_id: string
  bot_name: string
  input: string
  status: string
  kind: string
  session_id: string
  group_id: string
  started_at: number
  origin: RunOrigin
}
// Where a run came from. `turn` and `of` are set for the turns of an Evaluasi sequence.
export interface RunOrigin {
  type: 'chat' | 'cs' | 'marketing' | 'evaluasi' | 'group'
  case_id: string
  turn: number
  of: number
}
export interface SeqTurn {
  turn: number
  run_id: string
  status: string
  input: string
  output: string
  error: string
  result: RunResult
}
export interface Sequence {
  id: string
  bot_id: string
  session_id: string
  case_id: string
  status: 'queued' | 'running' | 'completed' | 'failed' | 'stopped'
  current_turn: number
  of: number
  run_ids: string[]
  turns: SeqTurn[]
  error: string
}
export interface Session {
  id: string
  title: string
  preview: string
  messageCount: number
  lastActive: number // epoch seconds
  model: string
  source: 'web' | 'telegram' // 'telegram' when the conversation came from the agent's Telegram bot
  peer?: PeerRef // K4; ada bila sesi dimulai pegawai lain
}
// Ingatan: one remembered entry. `id` is stable for the exact text, so a changed entry rejects the delete.
export interface MemoryItem {
  id: string
  text: string
}
export interface MemoryInfo {
  items: MemoryItem[]
  aboutYou: MemoryItem[]
  limit: { used: number; max: number }
  aboutLimit: { used: number; max: number }
}
export interface ToolChip {
  id: string
  tool: string
  preview?: string
  status: 'run' | 'done' | 'bad'
}
export interface Approval {
  request_id: string
  description: string
  choices: string[]
}
export interface Clarify {
  request_id: string
  execution_generation: number
  question: string
  choices: string[]
}
export const toClarify = (d: Raw | null | undefined): Clarify | undefined =>
  d && typeof d.question === 'string' && d.question
    ? { request_id: asStr(d.request_id), execution_generation: Number(d.execution_generation) || 0, question: d.question, choices: Array.isArray(d.choices) ? d.choices.map((c: unknown) => asStr(c)) : [] }
    : undefined
export interface ChatMessage {
  key: string
  role: 'user' | 'assistant'
  content: string
  reasoning: string
  seconds?: number // whole-run duration, matched from /thinking by identical reasoning text
  tools: ToolChip[]
  tokens?: { input: number; output: number }
  stopped?: boolean
  error?: string
  approval?: Approval
  clarify?: Clarify
  notes?: string[]
  kb?: KbItem[] // Knowledge Base items saved from this message's links (result), shown under the bubble
  kbBusy?: boolean // the message asks to save a link and the BFF is still reading it
  attachments?: Attachment[] // non-text results of this run (R1)
  from_bot?: string // K4: baris "user" ditulis pegawai lain (id pegawai)
  to_bots?: PeerLink[] // K4: baris "assistant" meneruskan ke pegawai lain
}
export interface ActivityRow {
  id: string
  time: number
  bot_id: string
  bot_name: string
  tool: string
  status: 'ok' | 'error'
  duration: number // seconds
  preview: string
  link: string // hash route or ''
  where: string
}

// ---- R1 Hasil non-teks ----
export interface Attachment {
  id: string
  name: string
  mime: string
  bytes: number
  width?: number
  height?: number
  duration_ms?: number
  url: string // "/api/artifacts/{id}" (contract); screens never use it directly, they go through api.artifactBlob(id)
  thumb_url?: string // same: the thumbnail is read through api.artifactBlob(id, true)
}

// ---- R5 Cara kerja khusus ----
export type SkillScan = 'safe' | 'caution' | 'dangerous'
export interface SkillFile {
  name: string // ^[a-z0-9]+(-[a-z0-9]+)*$, the same as the folder name
  title: string // plain owner-facing name for a builtin package skill; '' when the BFF does not send it
  description: string
  category: string // default "khusus"
  bytes: number
  updated_at: number // epoch seconds
  scan: SkillScan
  enabled: boolean
  source: 'builtin' | 'user' | 'template'
  can_edit: boolean | null // false for a package's builtin skill; null = the BFF does not say yet
}
export interface SkillFileList {
  items: SkillFile[]
  can_edit: boolean | null // null = the BFF does not say yet (contract gap G6): the screen uses useIsAdmin()
}
export interface SkillFileDetail {
  name: string
  category: string
  content: string
  scan: SkillScan
  scan_note: string // the reason for "caution" in plain words; '' when the BFF does not send it (gap G6)
  versions: { id: string; created_at: number }[]
}

// ---- R4 Akun AI ----
export const AI_KEY_PROVIDERS = ['anthropic', 'openai', 'gemini', 'opencode-zen', 'opencode-go'] as const
export type AiProviderId = 'openrouter' | (typeof AI_KEY_PROVIDERS)[number]
export interface AiProvider {
  id: AiProviderId
  connected: boolean
  last4?: string
  status?: 'ok' | 'invalid'
  method: 'oauth' | 'api_key'
  checked_at?: number // epoch seconds, when the BFF sends it
}
export interface AiUnavailable {
  id: string // claude-subscription | chatgpt-subscription | copilot
  reason: string // an honest sentence from the BFF
}
export interface AiAccounts {
  providers: AiProvider[]
  unavailable: AiUnavailable[]
}

// ---- R3 Telegram ----
export type TelegramState = 'none' | 'pending' | 'connected' | 'error'
export interface TelegramPerson {
  id: string // the Telegram ID (digits) as a string
  name: string
  owner?: boolean // gap G8: without it the first person in the list is the owner
}
export interface TelegramPairing {
  pairing_id: string
  link: string // https://t.me/newbot/pegawai_ai_bot/<username>?name=<name>
  qr_text: string // the text encoded in the QR (the same as link)
  expires_at: number // epoch seconds
}
export interface TelegramInfo {
  status: TelegramState
  username?: string // without "@"
  allowed: TelegramPerson[]
  pending: TelegramPerson[] // people asking for access (gap G8); [] when the BFF does not send it
  error?: string
  pairing?: TelegramPairing // only when the BFF resends the link while pending (gap G8)
}

// ---- R2 Instagram + Canva ----
export type SocialStatus = 'draft' | 'awaiting_approval' | 'publishing' | 'published' | 'failed'
export interface SocialPost {
  id: string
  platform: 'instagram'
  caption: string
  attachment_ids: string[]
  status: SocialStatus
  remote_id?: string
  permalink?: string
  error?: string
  created_at: number
  published_at: number // 0 when not published yet
}
// The content of PendingAction.payload for kind === "social_publish_post" (proposed shape, gap G9)
export interface SocialActionPayload {
  platform: 'instagram'
  kind: 'image' | 'carousel' | 'reel'
  caption: string
  attachment_ids: string[]
  attachments?: Attachment[] // preview; when absent the screen fetches the files and reads their kind
  draft_id: string
  account?: string // "@username"
  permalink?: string
}
export const isSocialAction = (a: PendingAction) => a.kind === 'social_publish_post'

// ---- Output ----
export type OutputKind = 'image' | 'video' | 'audio' | 'document' | 'table'
export const OUTPUT_KINDS: OutputKind[] = ['image', 'video', 'audio', 'document', 'table']
export interface OutputItem extends Attachment {
  bot_id: string
  created_at: number // epoch detik
  session_id?: string
  group_id?: string
  task_id?: string
  run_id?: string
}
export interface OutputPage {
  items: OutputItem[]
  next: string | null // kursor buram untuk halaman berikutnya
  counts: Record<OutputKind, number> | null // null bila BFF tidak mengirim
}
export interface OutputFilter {
  bot_id?: string
  type?: OutputKind
  before?: string
  limit?: number
}

// ---- WhatsApp hanya untuk CS ----
export const isCsBot = (b: Pick<Bot, 'team'>) => b.team === 'customer_support' || b.team === 'cs'
export const canWhatsApp = (b: Pick<Bot, 'team' | 'channels'>) => (b.channels ? b.channels.whatsapp : isCsBot(b))

// ---- Handover ----
export type HandoverState = 'bot' | 'needs_human' | 'human'
export type HandoverReason = 'asked_human' | 'complaint' | 'refund' | 'bot_unsure' | 'other'
export interface Conversation {
  id: string
  channel: 'whatsapp'
  customer: string // nama tampil; '' -> layar menulis "Pelanggan"
  phone_tail: string // 4 digit terakhir
  bot_id: string
  state: HandoverState
  reason: HandoverReason | ''
  taken_by: string // '' bila tidak ada
  resume_at: number // epoch detik; 0 bila tidak ada
  last_message: string
  last_at: number
  message_count: number
  since: number // sejak kapan state sekarang
}
export interface ConversationCounts {
  needs_human: number
  human: number
  bot: number
}
export interface ConversationPage {
  items: Conversation[]
  next: string | null
  counts: ConversationCounts
}
export interface ConversationMessage {
  id: string
  from: 'customer' | 'bot' | 'staff' | 'system'
  bot_id: string
  text: string
  at: number
}
export interface ConversationMessagePage {
  items: ConversationMessage[]
  next: string | null
}

// ---- Pegawai ke pegawai ----
export interface PeerRef {
  bot_id: string
  name: string
  link: string // rute hash tanpa '#'; '' bila tidak diketahui
}
export interface PeerLink {
  bot_id: string
  link: string
}

export interface EvalScore {
  score: number | null
  reason: string
}
// Version snapshot the BFF records on every run. Values are real or "tidak diketahui".
export interface RunMeta {
  hermes_version: string
  model: string
  provider: string
  bot_id: string
  soul_hash: string
  toolsets: string[] | string
  instructions_mode: string
  bff_commit?: string
}
// Optional workflow context of a run (contract section 2): the BFF builds instructions and retrieves knowledge.
export interface RunCtx {
  workflow?: 'cs' | 'marketing'
  stage?: string
  test_mode?: boolean
}
export interface CompareRun {
  run_id: string
  session_id: string | null
  bot_id: string
  output: string
  tokens: number
  duration: number | null
  meta: Partial<RunMeta>
}
export interface Comparison {
  mode: 'repeat' | 'agents'
  consistency: 'konsisten' | 'tidak_konsisten'
  note: string
  runs: CompareRun[]
}
export interface EvalSummary {
  cases: { case_id: string; verdict: 'pass' | 'fail' | 'blocked' }[]
  counts: { pass: number; fail: number; blocked: number }
  total_evaluations: number
  dimensions: Record<string, { avg: number | null; n: number }>
  latest_at: number
}
export interface EvalInput {
  case_id: string
  bot_id: string
  session_id: string | null
  run_id: string | null
  prompt: string
  expected: string
  actual: string
  scores: Record<string, EvalScore>
  verdict: 'pass' | 'fail' | 'blocked'
  notes: { errors: string; improvements: string; critical: boolean; reviewed_on: string }
  reviewer: string
  comparison?: Comparison | null
}
export interface Evaluation extends EvalInput {
  id: string
  created_at: number
  meta: Partial<RunMeta>
}
const toEval = (r: Raw): Evaluation => ({
  id: asStr(r.id),
  case_id: asStr(r.case_id),
  bot_id: asStr(r.bot_id),
  session_id: r.session_id ?? null,
  run_id: r.run_id ?? null,
  prompt: asStr(r.prompt),
  expected: asStr(r.expected),
  actual: asStr(r.actual),
  scores: (r.scores ?? {}) as Record<string, EvalScore>,
  verdict: r.verdict === 'pass' || r.verdict === 'blocked' ? r.verdict : 'fail',
  notes: { errors: asStr(r.notes?.errors), improvements: asStr(r.notes?.improvements), critical: r.notes?.critical === true, reviewed_on: asStr(r.notes?.reviewed_on) },
  reviewer: asStr(r.reviewer),
  created_at: epoch(r.created_at),
  meta: r.meta && typeof r.meta === 'object' ? r.meta : {},
  comparison: r.comparison && typeof r.comparison === 'object' && Array.isArray(r.comparison.runs) ? (r.comparison as Comparison) : null,
})

// ---- normalisers ----
const strList = (x: unknown): string[] => (Array.isArray(x) ? x.map((v) => asStr(v)).filter(Boolean) : [])
// A field default can still name another variable ({{kontak_eskalasi}}). The owner reads a phrase, never braces.
const VAR_WORDS: Record<string, string> = {
  brand_name: 'nama usaha',
  brand_links: 'tautan usaha',
  target_audience: 'pelanggan utama',
  tone_preference: 'gaya bicara',
  jam_operasional: 'jam operasional',
  kontak_eskalasi: 'kontak eskalasi',
  alat_halaman: 'alat halaman',
  tim_pegawai_ai_aktif: 'tim Anda',
  kode_instance: 'kode pegawai',
  cakupan_instance: 'seluruh usaha',
}
const plainVar = (s: string): string => (s.includes('{{') ? s.replace(/\{\{\s*([a-z0-9_]+)\s*\}\}/gi, (_m, key: string) => VAR_WORDS[key] ?? 'mengikuti pengaturan usaha').replace(/\s+/g, ' ').trim() : s)
// GET /templates predates K8: a reply without `kind` is the five builtin employees, not a package.
const toTemplate = (r: Raw): Template => {
  const division = r.division && typeof r.division === 'object' ? { id: asStr(r.division.id), name: asStr(r.division.name, asStr(r.division.id)) } : null
  return {
    id: asStr(r.id),
    kind: r.kind === 'package' ? 'package' : 'builtin',
    name: asStr(r.name),
    role: asStr(r.role),
    team: asStr(r.team),
    color: asStr(r.color),
    description: asStr(r.description ?? r.short),
    code: asStr(r.code, asStr(r.id)),
    division,
    title: asStr(r.title, asStr(r.role)),
    summary: asStr(r.summary, asStr(r.description ?? r.short)),
    default_name: asStr(r.default_name),
    name_alternates: strList(r.name_alternates),
    skills: list(r.skills).map((s) => ({ name: asStr(s.name), title: asStr(s.title, asStr(s.name)), description: asStr(s.description) })),
    fields: list(r.fields).map((f) => ({ key: asStr(f.key), label: asStr(f.label, asStr(f.key)), help: asStr(f.help), default: plainVar(asStr(f.default)) })),
    channels: strList(r.channels),
    schedules: list(r.schedules).map((s) => ({ id: asStr(s.id), title: asStr(s.title), when: asStr(s.when) })),
    approvals: strList(r.approvals),
    human_only: strList(r.human_only),
    knowledge: { allowed: strList(r.knowledge?.allowed), denied: strList(r.knowledge?.denied) },
    model_tier: asStr(r.model_tier),
    tools_unavailable: strList(r.tools_unavailable),
  }
}
const toSector = (r: Raw): Sector => {
  const rel = (r.template_relevance && typeof r.template_relevance === 'object' ? r.template_relevance : {}) as Raw
  return {
    id: asStr(r.id),
    name_id: asStr(r.name_id, asStr(r.name)),
    example_needs_id: asStr(r.example_needs_id),
    special_boundary_id: asStr(r.special_boundary_id),
    onboarding_auto_select_roles: strList(r.onboarding_auto_select_roles),
    template_relevance: {
      sangat_relevan: strList(rel.sangat_relevan),
      relevan: strList(rel.relevan),
      opsional: strList(rel.opsional),
    },
  }
}
// Onboarding needs both lists at once: GET /templates answers {templates, sectors} (a bare array while the
// sector list rolls out), so one call fills the screen.
const fetchStart = async (): Promise<{ templates: Template[]; sectors: Sector[] }> => {
  const r = await call<Raw>('GET', '/templates')
  return {
    templates: list(Array.isArray(r) ? r : r.templates).map(toTemplate),
    sectors: list(r.sectors).map(toSector),
  }
}
const toBusinessProfile = (r: Raw): BusinessProfile => {
  const values: Record<string, string> = {}
  if (r.values && typeof r.values === 'object') for (const [k, v] of Object.entries(r.values as Raw)) values[k] = plainVar(asStr(v))
  return {
    values,
    fields: list(r.fields).map((f) => ({ key: asStr(f.key), label: asStr(f.label, asStr(f.key)), help: asStr(f.help), required: f.required === true, default: asStr(f.default) })),
    complete: r.complete === true,
  }
}
const toBot = (r: Raw): Bot => ({
  id: asStr(r.id),
  name: asStr(r.name, asStr(r.id)),
  role: asStr(r.role),
  team: asStr(r.team, 'Tanpa tim'),
  color: asStr(r.color),
  builtin: r.builtin === true,
  status: r.status === 'working' || r.status === 'discussing' ? r.status : 'idle',
  activity: asStr(r.activity),
  about: asStr(r.about),
  createdAt: epoch(r.created_at),
  deleteError: asStr(r.delete_error),
  model: asStr(r.model),
  provider: asStr(r.provider),
  effort: asStr(r.reasoning_effort),
  channels: r.channels && typeof r.channels === 'object' ? { whatsapp: (r.channels as Raw).whatsapp === true } : undefined,
  template_code: asStr(r.template_code),
})
const toMoney = (r: Raw): Money => ({ usd: asStr(r.usd, '0'), label: asStr(r.label, '$0') })
const toLimits = (r: Raw = {}): Limits => ({
  monthly_usd: r.monthly_usd == null ? null : toMoney(r.monthly_usd),
  group_send_token_budget: r.group_send_token_budget == null ? null : asNum(r.group_send_token_budget),
  max_bots: asNum(r.max_bots),
  max_groups: asNum(r.max_groups),
  max_concurrent_runs: asNum(r.max_concurrent_runs),
})
const toLimitInfo = (u: Raw = {}): LimitInfo => ({
  cost: toMoney(u.cost ?? {}),
  limit: u.limit ? toMoney(u.limit) : null,
  remaining: u.remaining ? toMoney(u.remaining) : null,
  percent: u.percent == null ? null : asNum(u.percent),
  state: u.state === 'warning' || u.state === 'exceeded' ? u.state : 'normal',
  basis: u.basis === 'estimated' ? 'estimated' : 'measured',
})
const toPlan = (r: Raw): Plan => ({
  id: asStr(r.id),
  name: asStr(r.name, asStr(r.id)),
  price: asStr(r.price_label ?? r.price),
  ...toLimits(r.limits ?? r),
  max_seats: asNum(r.max_seats, asNum((r.limits as Raw)?.max_seats ?? r.max_bots)),
})
const toSeats = (r: Raw | undefined): Seats => ({
  used: asNum(r?.used),
  max: asNum(r?.max),
  plan: asStr(r?.plan),
  contact: asStr(r?.contact, 'admin@pegawai.ai'),
  full: r?.full === true,
})
const toPlanRef = (r: Raw | undefined): PlanRef => ({ id: asStr(r?.id), name: asStr(r?.name, asStr(r?.id)) })
const toReleased = (x: unknown): ReleasedItem => ({ id: asStr((x as Raw)?.id), name: asStr((x as Raw)?.name) })
const toRelease = (r: Raw | undefined): PlanRelease => ({
  bots: list(r?.bots).map(toReleased),
  groups: list(r?.groups).map(toReleased),
  members: list(r?.members).map(toReleased),
})
const PLAN_REQUEST_STATUSES = ['pending', 'approved', 'rejected', 'cancelled'] as const
const toPlanRequest = (r: Raw): PlanRequest => {
  const status = PLAN_REQUEST_STATUSES.find((x) => x === r.status) ?? 'pending'
  return {
    id: asStr(r.id),
    status,
    status_label: asStr(r.status_label),
    from: toPlanRef(r.from),
    to: toPlanRef(r.to),
    created_at: r.created_at ? asStr(r.created_at) : null,
    decided_at: r.decided_at ? asStr(r.decided_at) : null,
    note: asStr(r.note),
    release: toRelease(r.release as Raw | undefined),
    business: asStr(r.business),
  }
}
const toPlanOptions = (r: Raw): PlanOptions => {
  const items = (r.items as Raw) ?? {}
  const usage = (r.usage as Raw) ?? {}
  return {
    plan: toPlanRef(r.plan),
    plans: list(r.plans).map(toPlan),
    usage: { bots: asNum(usage.bots), groups: asNum(usage.groups), members: asNum(usage.members) },
    items: {
      bots: list(items.bots).map((b) => ({ id: asStr(b.id), name: asStr(b.name), role: asStr(b.role) })),
      groups: list(items.groups).map((g) => ({ id: asStr(g.id), name: asStr(g.name) })),
      members: list(items.members).map((m) => ({ id: asStr(m.id), name: asStr(m.name), email: asStr(m.email) })),
    },
    pending: r.pending ? toPlanRequest(r.pending as Raw) : null,
    requests: list(r.requests).map(toPlanRequest),
    contact: asStr(r.contact),
  }
}
const toArchived = (r: Raw): ArchivedView => {
  const usage = (r.usage as Raw) ?? {}
  const limits = (r.limits as Raw) ?? {}
  const can = (r.can as Raw) ?? {}
  return {
    plan: toPlanRef(r.plan),
    usage: { bots: asNum(usage.bots), groups: asNum(usage.groups), members: asNum(usage.members) },
    limits: { bots: asNum(limits.bots), groups: asNum(limits.groups), members: asNum(limits.members) },
    can: { bots: can.bots === true, groups: can.groups === true, members: can.members === true },
    bots: list(r.bots).map((b) => ({ id: asStr(b.id), name: asStr(b.name), role: asStr(b.role), archived_at: b.archived_at ? asStr(b.archived_at) : null })),
    groups: list(r.groups).map((g) => ({ id: asStr(g.id), name: asStr(g.name), archived_at: g.archived_at ? asStr(g.archived_at) : null })),
    members: list(r.members).map((m) => ({ id: asStr(m.id), name: asStr(m.name), email: asStr(m.email) })),
  }
}
const toMember = (r: Raw): WorkspaceMember => ({
  id: asStr(r.id),
  name: asStr(r.name),
  email: asStr(r.email),
  role: asStr(r.role),
  role_label: (['Pemilik', 'Admin', 'Karyawan'] as const).find((x) => x === r.role_label) ?? 'Karyawan',
  is_owner: r.is_owner === true,
  is_active: r.is_active !== false,
  must_change_password: r.must_change_password === true,
  created_at: r.created_at ? asStr(r.created_at) : null,
})
const toWorkspace = (r: Raw): WorkspaceInfo => ({
  workspace: { id: asStr((r.workspace as Raw)?.id) || null, name: asStr((r.workspace as Raw)?.name) },
  members: list(r.members).map(toMember),
  seats: toSeats(r.seats as Raw | undefined),
})
const INVITE_STATUSES = ['waiting', 'joined', 'expired', 'cancelled'] as const
const toInvite = (r: Raw): WorkspaceInvite => {
  const status = INVITE_STATUSES.find((x) => x === r.status) ?? 'waiting'
  return {
    id: asStr(r.id),
    email: asStr(r.email),
    role: asStr(r.role),
    role_label: (['Pemilik', 'Admin', 'Karyawan'] as const).find((x) => x === r.role_label) ?? 'Karyawan',
    status,
    status_label: asStr(r.status_label) || (status === 'waiting' ? 'Menunggu' : status === 'joined' ? 'Sudah bergabung' : status === 'expired' ? 'Kedaluwarsa' : 'Dibatalkan'),
    created_at: r.created_at ? asStr(r.created_at) : null,
    expires_at: r.expires_at ? asStr(r.expires_at) : null,
    joined_name: asStr(r.joined_name),
    joined_email: asStr(r.joined_email),
    joined_at: r.joined_at ? asStr(r.joined_at) : null,
  }
}
const toMe = (r: Raw): Me => {
  const p = typeof r.plan === 'string' ? { id: r.plan, name: r.plan } : { id: asStr(r.plan?.id), name: asStr(r.plan?.name, asStr(r.plan?.id)) }
  const u = r.usage ?? {}
  const user = (r.user as Raw) ?? {}
  return {
    plan: p,
    limits: { ...toLimits(r.limits ?? r.plan), max_seats: asNum((r.limits as Raw)?.max_seats) },
    usage: {
      tokens_month: asNum(u.tokens_month),
      bots: asNum(u.bots),
      groups: asNum(u.groups),
      active_runs: asNum(u.active_runs),
      members: asNum(u.members),
      period_end: asStr(u.period_end),
      storage: u.storage && typeof u.storage === 'object'
        ? { used_bytes: asNum(u.storage.used_bytes), quota_bytes: asNum(u.storage.quota_bytes), percent: asNum(u.storage.percent) }
        : null,
      ...toLimitInfo(u),
    },
    user: {
      id: asStr(user.id),
      name: asStr(user.name),
      email: asStr(user.email),
      role: asStr(user.role),
      can_manage: user.can_manage === true,
      workspace_id: asStr(user.workspace_id) || null,
      workspace_name: asStr(user.workspace_name),
      colorbox: user.colorbox === true,
      platform_admin: user.platform_admin === true,
    },
    seats: toSeats(r.seats as Raw | undefined),
  }
}
const toGroup = (r: Raw): Group => {
  const m: unknown[] = Array.isArray(r.members) ? r.members : Array.isArray(r.bot_ids) ? r.bot_ids : []
  return {
    id: asStr(r.id),
    name: asStr(r.name),
    members: m.map((x) => (typeof x === 'string' ? x : asStr((x as Raw).bot_id ?? (x as Raw).id))),
    humans: list(r.humans).map((h) => ({ id: asStr((h as Raw).id), name: asStr((h as Raw).name), role_label: asStr((h as Raw).role_label) })),
    mention_only: r.mention_only === true,
    running: r.running === true || r.status === 'running',
  }
}
export const toGroupMsg = (r: Raw): GroupMsg => {
  const role = asStr(r.author ?? r.role ?? r.kind ?? r.sender)
  return {
    id: asStr(r.id),
    group_id: asStr(r.group_id),
    role: role === 'user' ? 'user' : role === 'system' ? 'system' : 'bot',
    bot_id: asStr(r.bot_id),
    text: asStr(r.text ?? r.content),
    run_id: asStr(r.run_id),
    created_at: epoch(r.created_at ?? r.time),
    sender: asStr(r.sender_name) || undefined,
    plan: r.plan ? toContentPlan(r.plan) : undefined,
    task: r.task ? { id: asStr((r.task as Raw).id), title: asStr((r.task as Raw).title) } : undefined,
    to_bot_ids: Array.isArray(r.to_bot_ids) ? r.to_bot_ids.map((x: unknown) => asStr(x)) : undefined,
  }
}
const toPlanState = (p: Raw): Pick<ContentPlan, 'task_id' | 'state'> => ({
  task_id: p.task_id ? asStr(p.task_id) : null,
  state: (['approved', 'cancelled', 'replaced'] as const).find((x) => x === p.state) ?? 'pending',
})
const toContentPlan = (p: Raw): ContentPlan => ({
  title: asStr(p.title),
  days: list(p.days).map((d) => ({ date: asStr(d.date), theme: asStr(d.theme), products: list(d.products).map((x) => asStr(x)), brief: asStr(d.brief), time: asStr(d.time, '09:00') })),
  ...toPlanState(p),
})
const toSchedule = (r: Raw): Schedule => ({
  id: asStr(r.id),
  title: asStr(r.title),
  status: r.status === 'paused' ? 'paused' : 'active',
  target: asStr(r.target),
  bot_id: asStr(r.bot_id),
  group_id: asStr(r.group_id),
  prompt: asStr(r.prompt),
  days: list(r.days).map((d) => asNum(d)),
  time: asStr(r.time),
  timezone: asStr(r.timezone),
  next_at: epoch(r.next_at),
})
const TCOL: TaskColumnId[] = ['queue', 'running', 'needs_you', 'done', 'archived']
const toTaskAction = (r: Raw): TaskAction => ({ id: asStr(r.id), label: asStr(r.label), confirm: asStr(r.confirm) })
const toTaskCard = (r: Raw): TaskCard => ({
  id: asStr(r.id),
  title: asStr(r.title),
  column: TCOL.find((x) => x === r.column) ?? 'done',
  status: asStr(r.status),
  kind: r.kind === 'plan' ? 'plan' : 'task',
  priority: asNum(r.priority),
  assignee: r.assignee ? { kind: r.assignee.group ? 'group' : 'bot', id: asStr(r.assignee.group ?? r.assignee.bot), name: asStr(r.assignee.name), color: asStr(r.assignee.color, 'slate') } : null,
  parent: r.parent ? { id: asStr(r.parent.id), title: asStr(r.parent.title) } : null,
  scheduled_at: epoch(r.scheduled_at),
  block_kind: asStr(r.block_kind),
  outcome: (['ok', 'failed', 'cancelled'] as const).find((x) => x === r.outcome) ?? null,
  line: asStr(r.line),
  cost: r.cost ? toMoney(r.cost) : null,
  estimated: r.estimated === true,
  link: asStr(r.link),
  children_done: asNum(r.children_done),
  children_total: asNum(r.children_total),
  primary: r.primary_action ? toTaskAction(r.primary_action) : null,
  more: list(r.more_actions).map(toTaskAction),
})
const toTaskDetail = (r: Raw): TaskDetail => ({
  ...toTaskCard(r),
  body: asStr(r.body),
  result: asStr(r.result),
  attempts: asNum(r.attempts),
  source: asStr(r.source),
  editable: r.editable === true,
  comments: list(r.comments).map((c) => ({ id: asStr(c.id), author: (['user', 'bot', 'system'] as const).find((x) => x === c.author) ?? 'system', bot_id: asStr(c.bot_id), text: asStr(c.text), at: epoch(c.created_at) })),
  events: list(r.events).map((e) => ({ kind: asStr(e.kind), at: epoch(e.created_at), from: asStr(e.payload?.from), to: asStr(e.payload?.to) })),
  runs: list(r.runs).map((x) => ({ id: asStr(x.id), status: asStr(x.status), at: epoch(x.at), cost: x.cost ? toMoney(x.cost) : null })),
  children: list(r.children).map(toTaskCard),
  attachments: toAttachments(r.attachments),
})
const toTaskBoard = (r: Raw): TaskBoard => ({
  columns: list(r.columns).map((c) => ({ id: TCOL.find((x) => x === c.id) ?? 'done', label: asStr(c.label), hint: asStr(c.hint), total: asNum(c.total), cards: list(c.cards).map(toTaskCard) })),
})
export const toRun = (r: Raw): RunInfo => ({
  id: asStr(r.id),
  bot_id: asStr(r.bot_id),
  bot_name: asStr(r.bot_name ?? r.bot),
  input: asStr(r.input ?? r.input_short),
  status: asStr(r.status),
  kind: asStr(r.kind, 'chat'),
  session_id: asStr(r.session_id),
  group_id: asStr(r.group_id),
  started_at: epoch(r.started_at ?? r.created_at),
  origin: toOrigin(r.origin),
})
const ORIGINS = ['chat', 'cs', 'marketing', 'evaluasi', 'group'] as const
const toOrigin = (o: Raw | null | undefined): RunOrigin => ({
  type: ORIGINS.find((t) => t === o?.type) ?? 'chat',
  case_id: asStr(o?.case_id),
  turn: asNum(o?.turn),
  of: asNum(o?.of),
})
const SEQ_STATUS = ['queued', 'running', 'completed', 'failed', 'stopped'] as const
const toSeq = (r: Raw): Sequence => ({
  id: asStr(r.id),
  bot_id: asStr(r.bot_id),
  session_id: asStr(r.session_id),
  case_id: asStr(r.origin?.case_id),
  status: SEQ_STATUS.find((t) => t === r.status) ?? 'failed',
  current_turn: asNum(r.current_turn),
  of: asNum(r.of),
  run_ids: list(r.run_ids).map((x) => asStr(x)),
  turns: list(r.turns).map((t) => ({ turn: asNum(t.turn), run_id: asStr(t.run_id), status: asStr(t.status), input: asStr(t.input), output: asStr(t.output), error: asStr(t.error), result: toRunResult(t) })),
  error: asStr(r.error),
})
const toSession = (s: Raw): Session => ({
  id: asStr(s.id),
  title: asStr(s.title),
  preview: asStr(s.preview),
  messageCount: asNum(s.message_count ?? s.messageCount),
  lastActive: epoch(s.last_active ?? s.started_at ?? s.updated_at),
  model: asStr(s.model),
  source: s.source === 'telegram' ? 'telegram' : 'web',
  peer: s.peer && typeof s.peer === 'object' && (s.peer as Raw).bot_id ? toPeer(s.peer as Raw) : undefined,
})

export const toAttachment = (r: Raw): Attachment | null => {
  const id = asStr(r.id)
  if (!id) return null
  const a: Attachment = { id, name: asStr(r.name, 'berkas'), mime: asStr(r.mime).toLowerCase(), bytes: asNum(r.bytes), url: asStr(r.url, `/api/artifacts/${id}`) }
  if (r.width != null) a.width = asNum(r.width)
  if (r.height != null) a.height = asNum(r.height)
  if (r.duration_ms != null) a.duration_ms = asNum(r.duration_ms)
  if (r.thumb_url) a.thumb_url = asStr(r.thumb_url)
  return a
}
export const toAttachments = (x: unknown): Attachment[] => list(x).map(toAttachment).filter((a): a is Attachment => a !== null)

export const toOutputItem = (r: Raw): OutputItem | null => {
  const a = toAttachment(r)
  if (!a) return null
  return {
    ...a,
    bot_id: asStr(r.bot_id),
    created_at: epoch(r.created_at),
    session_id: r.session_id ? asStr(r.session_id) : undefined,
    group_id: r.group_id ? asStr(r.group_id) : undefined,
    task_id: r.task_id ? asStr(r.task_id) : undefined,
    run_id: r.run_id ? asStr(r.run_id) : undefined,
  }
}
const toOutputPage = (r: Raw): OutputPage => ({
  items: list(r).map(toOutputItem).filter((x): x is OutputItem => x !== null),
  next: typeof r?.next === 'string' && r.next ? r.next : null,
  counts: r?.counts && typeof r.counts === 'object' ? (Object.fromEntries(OUTPUT_KINDS.map((k) => [k, asNum((r.counts as Raw)[k])])) as Record<OutputKind, number>) : null,
})

const HV_STATES: HandoverState[] = ['bot', 'needs_human', 'human']
const HV_REASONS: HandoverReason[] = ['asked_human', 'complaint', 'refund', 'bot_unsure', 'other']
export const toConversation = (r: Raw): Conversation => ({
  id: asStr(r.id),
  channel: 'whatsapp',
  customer: asStr(r.customer ?? r.customer_name),
  phone_tail: asStr(r.phone_tail).slice(-4),
  bot_id: asStr(r.bot_id),
  state: HV_STATES.find((s) => s === r.state) ?? 'bot',
  reason: HV_REASONS.find((s) => s === r.reason) ?? '',
  taken_by: asStr(r.taken_by),
  resume_at: epoch(r.resume_at),
  last_message: asStr(r.last_message),
  last_at: epoch(r.last_at),
  message_count: asNum(r.message_count),
  since: epoch(r.since ?? r.last_at),
})
const toConversationPage = (r: Raw): ConversationPage => ({
  items: list(r).map(toConversation),
  next: typeof r?.next === 'string' && r.next ? r.next : null,
  counts: { needs_human: asNum(r?.counts?.needs_human), human: asNum(r?.counts?.human), bot: asNum(r?.counts?.bot) },
})
const toConversationMessage = (r: Raw): ConversationMessage => ({
  id: asStr(r.id),
  from: (['customer', 'bot', 'staff', 'system'] as const).find((x) => x === r.from) ?? 'system',
  bot_id: asStr(r.bot_id),
  text: asStr(r.text),
  at: epoch(r.at ?? r.created_at),
})

const toPeer = (r: Raw): PeerRef => ({ bot_id: asStr(r.bot_id), name: asStr(r.name), link: asStr(r.link) })

const SCANS: SkillScan[] = ['safe', 'caution', 'dangerous']
// An unknown scan reads as "caution": never show "safe" unless the BFF says so.
const toSkillFile = (r: Raw): SkillFile => ({
  name: asStr(r.name),
  title: asStr(r.title),
  description: asStr(r.description),
  category: asStr(r.category, 'khusus'),
  bytes: asNum(r.bytes),
  updated_at: epoch(r.updated_at),
  scan: SCANS.find((s) => s === r.scan) ?? 'caution',
  enabled: r.enabled === true,
  // K8 source values are builtin|custom; the older R5 shapes were template|user. "custom" is an owner-written file.
  source: r.source === 'builtin' ? 'builtin' : r.source === 'template' ? 'template' : 'user',
  can_edit: typeof r.can_edit === 'boolean' ? r.can_edit : null,
})
const toSkillFileDetail = (r: Raw): SkillFileDetail => ({
  name: asStr(r.name),
  category: asStr(r.category, 'khusus'),
  content: asStr(r.content),
  scan: SCANS.find((s) => s === r.scan) ?? 'caution',
  scan_note: asStr(r.scan_note ?? r.scan_reason),
  versions: list(r.versions).map((v) => ({ id: asStr(v.id), created_at: epoch(v.created_at) })),
})

const AI_IDS: string[] = ['openrouter', ...AI_KEY_PROVIDERS]
const toAiAccounts = (r: Raw): AiAccounts => {
  const rows = list(r.providers)
  return {
    providers: rows
      .filter((p) => AI_IDS.includes(asStr(p.id)) && p.available !== false)
      .map((p) => ({
        id: asStr(p.id) as AiProviderId,
        connected: p.connected === true,
        last4: p.last4 ? asStr(p.last4) : undefined,
        status: p.status === 'invalid' ? 'invalid' : p.status === 'ok' ? 'ok' : undefined,
        method: p.method === 'oauth' ? 'oauth' : 'api_key',
        checked_at: p.checked_at ? epoch(p.checked_at) : undefined,
      })),
    unavailable: rows.filter((p) => p.available === false).map((p) => ({ id: asStr(p.id), reason: asStr(p.reason) })),
  }
}

const toPerson = (p: Raw): TelegramPerson => ({ id: asStr(p.id), name: asStr(p.name, 'Tanpa nama'), owner: p.owner === true ? true : undefined })
const toPairing = (r: Raw): TelegramPairing => ({ pairing_id: asStr(r.pairing_id), link: asStr(r.link), qr_text: asStr(r.qr_text ?? r.link), expires_at: epoch(r.expires_at) })
const TG: TelegramState[] = ['none', 'pending', 'connected', 'error']
const toTelegram = (r: Raw): TelegramInfo => ({
  status: TG.find((s) => s === r.status) ?? 'none',
  username: r.username ? asStr(r.username).replace(/^@/, '') : undefined,
  allowed: list(r.allowed).map(toPerson),
  pending: list(r.pending).map(toPerson),
  error: r.error ? asStr(r.error) : undefined,
  pairing: r.pairing && typeof r.pairing === 'object' ? toPairing(r.pairing as Raw) : undefined,
})

const toSocialPost = (r: Raw): SocialPost => ({
  id: asStr(r.id),
  platform: 'instagram',
  caption: asStr(r.caption),
  attachment_ids: Array.isArray(r.attachment_ids) ? r.attachment_ids.map((x: unknown) => asStr(x)) : [],
  status: (['draft', 'awaiting_approval', 'publishing', 'published', 'failed'] as const).find((s) => s === r.status) ?? 'draft',
  remote_id: r.remote_id ? asStr(r.remote_id) : undefined,
  permalink: r.permalink ? asStr(r.permalink) : undefined,
  error: r.error ? asStr(r.error) : undefined,
  created_at: epoch(r.created_at),
  published_at: epoch(r.published_at),
})

// Contract: an instagram item carries account:{username,type}. Other items keep a string. Missing fields get safe values.
const toConnection = (r: Raw): Connection => {
  const acc = r.account && typeof r.account === 'object' ? (r.account as Raw) : null
  return {
    ...(r as unknown as Connection),
    account: acc ? (acc.username ? `@${asStr(acc.username).replace(/^@/, '')}` : null) : r.account ? asStr(r.account) : null,
    account_type: acc && ['BUSINESS', 'CREATOR', 'PERSONAL'].includes(asStr(acc.type)) ? (asStr(acc.type) as Connection['account_type']) : undefined,
    redirect_uri: asStr(r.redirect_uri),
    setup: Array.isArray(r.setup) ? (r.setup as Connection['setup']) : [],
    connected_at: r.connected_at ? asStr(r.connected_at) : null,
  }
}
const toMemoryItem = (x: Raw): MemoryItem => ({ id: asStr(x.id), text: asStr(x.text) })
const toMemory = (r: Raw): MemoryInfo => {
  const limit = (r.limit && typeof r.limit === 'object' ? r.limit : {}) as Raw
  const aboutLimit = (r.about_limit && typeof r.about_limit === 'object' ? r.about_limit : {}) as Raw
  return {
    items: list(r.items).map(toMemoryItem),
    aboutYou: list(r.about_you).map(toMemoryItem),
    limit: { used: asNum(limit.used), max: asNum(limit.max, 2200) },
    aboutLimit: { used: asNum(aboutLimit.used), max: asNum(aboutLimit.max, 1375) },
  }
}
const toActivity = (r: Raw): ActivityRow => {
  const group_id = asStr(r.group_id)
  const bot_id = asStr(r.bot_id)
  const sid = asStr(r.session_id)
  return {
    id: asStr(r.id),
    time: epoch(r.time ?? r.created_at ?? r.ts),
    bot_id,
    bot_name: asStr(r.bot_name ?? r.bot, bot_id),
    tool: asStr(r.tool),
    status: asStr(r.status) === 'error' ? 'error' : 'ok',
    duration: asNum(r.duration),
    preview: asStr(r.preview),
    link: group_id ? `/grup/${encodeURIComponent(group_id)}` : bot_id ? `/chat/${encodeURIComponent(bot_id)}${sid ? '/' + encodeURIComponent(sid) : ''}` : '',
    where: asStr(r.group_name ?? r.chat_name ?? r.session_title),
  }
}

// Folds stored Hermes rows into chat turns: every assistant/tool row after a user row belongs to one assistant turn.
export function foldMessages(rows: Raw[]): ChatMessage[] {
  const out: ChatMessage[] = []
  let turn: ChatMessage | null = null
  for (const m of rows) {
    const key = `h-${m.id ?? out.length}`
    if (m.role === 'user') {
      turn = null
      out.push({ key, role: 'user', content: asStr(m.content), reasoning: '', tools: [], ...(m.from_bot_id ? { from_bot: asStr(m.from_bot_id) } : {}) })
    } else if (m.role === 'assistant' || m.role === 'tool') {
      if (!turn) {
        turn = { key, role: 'assistant', content: '', reasoning: '', tools: [] }
        out.push(turn)
      }
      if (m.role === 'tool') {
        turn.tools.push({ id: asStr(m.tool_call_id, key), tool: asStr(m.tool_name, 'tool'), status: 'done' })
      } else {
        const text = asStr(m.content).trim()
        if (text) turn.content += (turn.content ? '\n\n' : '') + text
        const why = asStr(m.reasoning_content || m.reasoning).trim()
        if (why) turn.reasoning += (turn.reasoning ? '\n\n' : '') + why
      }
      // Contract gap G1: assistant rows may carry the run's files. Only replace when this row has some.
      if (Array.isArray(m.attachments) && m.attachments.length) turn.attachments = toAttachments(m.attachments)
      if (Array.isArray(m.to_bots) && m.to_bots.length) turn.to_bots = m.to_bots.map((x: Raw) => ({ bot_id: asStr(x.bot_id), link: asStr(x.link) }))
    } // session_meta and anything else: hidden
  }
  return out
}

export const newKey = (p: string) => p + '-' + Math.random().toString(36).slice(2, 10)

// ---- calls ----
const q = (o: Record<string, string | number | undefined>) => {
  const s = new URLSearchParams()
  for (const [k, v] of Object.entries(o)) if (v !== undefined && v !== '') s.set(k, String(v))
  const t = s.toString()
  return t ? '?' + t : ''
}
const enc = encodeURIComponent

export interface AuthUser {
  id: string
  name: string
  email: string
  role: string
  company: string
  plan_id?: string
  workspace_id?: string | null
  workspace_name?: string
  must_change_password?: boolean
}

export interface BootstrapPayload {
  ok: boolean
  user: AuthUser
  must_change_password?: boolean
  features?: Record<string, unknown>
  me?: Me
  settings?: Settings
  bots?: Bot[]
  groups?: Group[]
  runs?: RunInfo[]
  actions?: PendingAction[]
  handover?: ConversationPage | null
}

export const api = {
  auth: {
    login: (email: string, password: string) =>
      call<{ token: string; user: AuthUser }>('POST', '/auth/login', { email, password }),
    register: (name: string, email: string, password: string, company: string, planId: string) =>
      call<{ token: string; user: AuthUser }>('POST', '/auth/register', { name, email, password, company, plan_id: planId }),
    me: () => call<{ ok: boolean; user: AuthUser }>('GET', '/auth/me'),
    logout: () => call<{ ok: boolean }>('POST', '/auth/logout'),
    changePassword: (current: string, next: string) =>
      call<{ ok: boolean; message: string }>('POST', '/auth/password', { current_password: current, new_password: next }),
  },
  bootstrap: async (): Promise<BootstrapPayload> => {
    const r = await call<Raw>('GET', '/bootstrap')
    const user = r.user as AuthUser
    if (r.must_change_password || user?.must_change_password) {
      return { ok: r.ok !== false, user, must_change_password: true }
    }
    return {
      ok: r.ok !== false,
      user,
      features: r.features && typeof r.features === 'object' ? (r.features as Record<string, unknown>) : undefined,
      me: r.me ? toMe(r.me as Raw) : undefined,
      settings: r.settings as Settings | undefined,
      bots: Array.isArray(r.bots) ? list(r.bots).map(toBot) : undefined,
      groups: Array.isArray(r.groups) ? list(r.groups).map(toGroup) : undefined,
      runs: Array.isArray(r.runs) ? list(r.runs).map(toRun) : undefined,
      actions: Array.isArray(r.actions) ? (r.actions as PendingAction[]) : undefined,
      handover: r.handover && typeof r.handover === 'object' ? toConversationPage(r.handover as Raw) : null,
    }
  },
  // The business: who works here and how many seats the plan includes (owner/admin only).
  workspace: async (): Promise<WorkspaceInfo> => toWorkspace(await call<Raw>('GET', '/workspace')),
  // Invite links: the primary way to add a person. The token is returned once, for the owner to share.
  invites: async (): Promise<WorkspaceInvite[]> =>
    list((await call<Raw>('GET', '/workspace/invites')).invites).map(toInvite),
  createInvite: async (m: { email: string; role: 'admin' | 'member' }) => {
    const r = await call<Raw>('POST', '/workspace/invites', m)
    return { invite: toInvite(r.invite as Raw), token: asStr(r.token), seats: toSeats(r.seats as Raw | undefined) }
  },
  cancelInvite: async (id: string) =>
    toInvite((await call<Raw>('POST', `/workspace/invites/${enc(id)}/cancel`)).invite as Raw),
  invitePreview: (token: string) => call<InvitePreview>('GET', `/invites/${enc(token)}`),
  acceptInvite: (token: string, name: string, password: string) =>
    call<{ token: string; user: AuthUser }>('POST', `/invites/${enc(token)}`, { name, password }),
  setMemberActive: async (id: string, isActive: boolean) =>
    toMember((await call<Raw>('PATCH', `/workspace/members/${enc(id)}`, { is_active: isActive })).member as Raw),
  // Catalog search used by the Marketing brief (ProductPicker): the route that exists on the BFF.
  productsSearch: (q: string, signal?: AbortSignal) =>
    call<{ data: CatalogProduct[]; count: number }>('GET', `/products/search?q=${encodeURIComponent(q)}&limit=20`, undefined, signal),
  settings: () => call<Settings>('GET', '/settings'),
  saveSettings: (p: Partial<Settings>) => call<Settings>('PATCH', '/settings', p),
  models: (bot?: string) => call<ModelCatalog>('GET', `/models${q({ bot })}`), // bot: optional (gap G7)
  knowledge: () => call<KnowledgeInfo>('GET', '/settings/knowledge'),
  kbItems: () => call<KbItem[]>('GET', '/kb/items'),
  kbUpload: (file: File) => {
    const f = new FormData()
    f.append('file', file)
    return call<KbItem>('POST', '/kb/files', f)
  },
  kbAddLink: (url: string) => call<KbItem>('POST', '/kb/links', { url }),
  kbDelete: (id: string) => call<void>('DELETE', `/kb/items/${enc(id)}`),
  kbRefresh: (id: string) => call<KbItem>('POST', `/kb/items/${enc(id)}/refresh`),
  kbText: (id: string) => call<{ text: string; truncated: boolean }>('GET', `/kb/${enc(id)}/text`),
  // original file as a Blob (a plain link cannot be used: the token never goes into a URL)
  kbFile: (id: string): Promise<Blob> => blobFetch(`/kb/${enc(id)}/file`, 'Berkas asli tidak tersimpan.'),
  actions: (pendingOnly = false) => call<PendingAction[]>('GET', `/actions${pendingOnly ? '?status=pending' : ''}`),
  approveAction: (id: string) => call<PendingAction>('POST', `/actions/${enc(id)}/approve`),
  rejectAction: (id: string) => call<PendingAction>('POST', `/actions/${enc(id)}/reject`),
  connections: async (fresh = false) => list(await call('GET', `/connections${fresh ? '?fresh=1' : ''}`)).map(toConnection),
  connectStart: (p: ConnProvider) => call<{ url: string }>('POST', `/connections/${p}/start`),
  disconnect: (p: ConnProvider) => call<void>('DELETE', `/connections/${p}`),
  // Aplikasi: Hermes connector catalog and per-agent skills
  appsCatalog: (fresh = false) => call<AppsCatalog>('GET', `/apps/catalog${fresh ? '?fresh=1' : ''}`),
  appConnect: (id: string) => call<{ url?: string; connected?: boolean }>('POST', `/apps/${enc(id)}/connect`),
  appStatus: (id: string) => call<{ status: 'connected' | 'not_connected'; waiting: boolean }>('GET', `/apps/${enc(id)}/status`),
  appDisconnect: (id: string) => call<void>('POST', `/apps/${enc(id)}/disconnect`),
  skillsAll: () => call<{ agents: AgentSkills[] }>('GET', '/skills'),
  agentSkills: async (slug: string) => (await call<{ skills: Skill[] }>('GET', `/agents/${enc(slug)}/skills`)).skills,
  setSkill: async (slug: string, name: string, enabled: boolean) => (await call<{ skills: Skill[] }>('PUT', `/agents/${enc(slug)}/skills`, { name, enabled })).skills,
  driveFiles: async (q: string, page?: string | null): Promise<PickPage> => {
    const r = await call<{ files: PickItem[]; next: string | null }>('GET', `/connections/gdrive/files?q=${enc(q)}${page ? `&page=${enc(page)}` : ''}`)
    return { items: r.files, next: r.next }
  },
  driveImport: async (ids: string[]) => (await call<{ items: ImportResult[] }>('POST', '/connections/gdrive/import', { ids })).items,
  gmailDraft: (d: { to: string; subject: string; body: string }) => call<{ draft_id: string | null; url: string; account: string | null }>('POST', '/connections/gmail/draft', d),
  whatsappStatus: () => call<WhatsAppStatus>('GET', '/whatsapp/status'),
  whatsappMessages: (sender?: string) => call<WhatsAppMessage[]>('GET', `/whatsapp/messages${sender ? `?sender=${enc(sender)}` : ''}`),
  whatsappSimulate: (payload: { sender?: string; customer_name?: string; message: string; bot_id?: string }) =>
    call<WhatsAppSimulateResult>('POST', '/whatsapp/simulate', payload),
  toolsIntegrations: () => call<ToolsIntegrationsResult>('GET', '/tools/integrations'),
  notionStatus: () => call<{ status: 'connected' | 'not_connected'; waiting: boolean }>('GET', '/connections/notion/status'),
  notionStart: () => call<{ url?: string; opened?: boolean }>('POST', '/connections/notion/start'),
  exportHistory: (): Promise<Blob> => blobFetch('/export/history', 'Riwayat belum tersedia.'),
  me: async () => toMe(await call<Raw>('GET', '/me')),
  plans: async () => list(await call('GET', '/plans')).map(toPlan),
  planOptions: async (): Promise<PlanOptions> => toPlanOptions(await call<Raw>('GET', '/plan/options')),
  createPlanRequest: async (plan_id: string, release?: Record<'bots' | 'groups' | 'members', string[]>): Promise<PlanRequest> =>
    toPlanRequest(await call<Raw>('POST', '/plan/requests', { plan_id, release: release ?? {} })),
  cancelPlanRequest: async (id: string): Promise<PlanRequest> =>
    toPlanRequest(await call<Raw>('POST', `/plan/requests/${enc(id)}/cancel`)),
  platformPlanRequests: async (): Promise<{ requests: PlanRequest[]; pending: number }> => {
    const r = await call<Raw>('GET', '/platform/plan-requests')
    return { requests: list(r.requests).map(toPlanRequest), pending: asNum(r.pending) }
  },
  decidePlanRequest: async (id: string, approve: boolean, note = ''): Promise<PlanRequest> =>
    toPlanRequest(await call<Raw>('POST', `/platform/plan-requests/${enc(id)}/${approve ? 'approve' : 'reject'}`, { note })),
  archive: async (): Promise<ArchivedView> => toArchived(await call<Raw>('GET', '/workspace/archive')),
  reactivateArchived: (kind: 'bots' | 'groups' | 'members', id: string) =>
    call<Raw>('POST', `/workspace/archive/${kind}/${enc(id)}/reactivate`),
  // GET /templates feeds both lists; the onboarding screen reads them together with `start`.
  templates: async (): Promise<Template[]> => (await fetchStart()).templates,
  sectors: async (): Promise<Sector[]> => (await fetchStart()).sectors,
  start: fetchStart,
  template: async (code: string): Promise<Template> => toTemplate(await call<Raw>('GET', `/templates/${enc(code)}`)),
  businessProfile: async (): Promise<BusinessProfile> => toBusinessProfile(await call<Raw>('GET', '/business-profile')),
  saveBusinessProfile: async (values: Record<string, string>): Promise<BusinessProfile> => toBusinessProfile(await call<Raw>('PUT', '/business-profile', { values })),
  bots: async () => list(await call('GET', '/bots')).map(toBot),
  createBot: async (b: { name: string; role: string; team: string; color?: string; template?: string; persona?: string; values?: Record<string, string>; model?: string | null; provider?: string | null }) =>
    toBot(await call<Raw>('POST', '/bots', b)),
  bot: async (id: string): Promise<BotDetail> => {
    const r = await call<Raw>('GET', `/bots/${enc(id)}`)
    return { ...toBot(r), persona: asStr(r.persona), template: asStr(r.template) }
  },
  updateBot: async (id: string, p: { name?: string; role?: string; team?: string; color?: string; persona?: string; model?: string | null; provider?: string | null; reasoning_effort?: string | null }): Promise<BotDetail> => {
    const r = await call<Raw>('PATCH', `/bots/${enc(id)}`, p)
    return { ...toBot(r), persona: asStr(r.persona), template: asStr(r.template) }
  },
  tools: async (bot?: string): Promise<ToolsInfo> => {
    const r = await call<Raw>('GET', `/tools${q({ bot })}`)
    return {
      deny: Array.isArray(r.deny) ? r.deny.map((x: unknown) => asStr(x)) : [],
      bots: list(r.bots).map((b) => ({
        bot_id: asStr(b.bot_id),
        name: asStr(b.name),
        ok: b.ok === true,
        toolsets: list(b.toolsets).map((t) => ({
          name: asStr(t.name),
          label: asStr(t.label, asStr(t.name)),
          description: asStr(t.description),
          tools: Array.isArray(t.tools) ? t.tools.map((x: unknown) => asStr(x)) : [],
          enabled: t.enabled === true,
        })),
      })),
    }
  },
  deleteBot: (id: string) => call<void>('DELETE', `/bots/${enc(id)}`),
  // `next`: offset of the following page, null at the end. `sid` keeps the open conversation in the first page.
  sessions: async (botId: string, p: { limit?: number; offset?: number; sid?: string } = {}, signal?: AbortSignal) => {
    const r = await call<Raw>('GET', `/bots/${enc(botId)}/sessions${q(p)}`, undefined, signal)
    return { items: list(r).map(toSession).sort((a, b) => b.lastActive - a.lastActive), next: typeof r?.next === 'number' ? r.next : null }
  },
  // Stored rows, oldest first; `foldMessages` turns them into turns. Rows, not turns, because a page may start halfway a turn.
  messages: async (botId: string, sid: string, before?: string) => {
    const r = await call<Raw>('GET', `/bots/${enc(botId)}/sessions/${enc(sid)}/messages${q({ before })}`)
    const p = r?.pagination as Raw | undefined
    return { rows: list(r), next: p?.has_more ? asStr(p.next_cursor) : '' }
  },
  renameSession: (botId: string, sid: string, title: string) => call<void>('PATCH', `/bots/${enc(botId)}/sessions/${enc(sid)}`, { title }),
  deleteSession: (botId: string, sid: string) => call<void>('DELETE', `/bots/${enc(botId)}/sessions/${enc(sid)}`),
  memory: async (botId: string, signal?: AbortSignal) => toMemory(await call<Raw>('GET', `/bots/${enc(botId)}/memory`, undefined, signal)),
  deleteMemoryItem: (botId: string, itemId: string) => call<void>('DELETE', `/bots/${enc(botId)}/memory/${enc(itemId)}`),
  clearMemory: (botId: string) => call<void>('DELETE', `/bots/${enc(botId)}/memory?confirm=true`),
  startRun: async (botId: string, input: string, session_id?: string, instructions?: string, ctx?: RunCtx, kb_items?: string[]) => {
    const r = await call<Raw>('POST', `/bots/${enc(botId)}/runs`, { input, ...(kb_items?.length ? { kb_items } : {}), ...(session_id ? { session_id } : {}), ...(instructions ? { instructions } : {}), ...(ctx?.workflow ? { workflow: ctx.workflow, ...(ctx.stage ? { stage: ctx.stage } : {}), ...(ctx.test_mode ? { test_mode: true } : {}) } : {}) })
    return { run: toRun(r.run ?? r), session_id: asStr(r.session_id ?? r.run?.session_id), kb: (Array.isArray(r.kb) ? r.kb : []) as KbItem[] }
  },
  runs: async (status: 'active' | 'recent', limit?: number, bot?: string) => list(await call('GET', `/runs${q({ status, limit, bot })}`)).map(toRun),
  run: async (id: string) => {
    const r = await call<Raw>('GET', `/runs/${enc(id)}`)
    const x = r.run ?? r
    const t0 = epoch(x.started_at)
    const t1 = epoch(x.finished_at)
    return {
      ...toRun(x),
      output: asStr(x.output),
      tokens: asNum(x.total_tokens),
      seconds: t0 && t1 ? Math.max(0, t1 - t0) : null,
      meta: (x.meta && typeof x.meta === 'object' ? x.meta : {}) as Partial<RunMeta>,
      attachments: toAttachments(x.attachments),
    }
  },
  startSequence: async (botId: string, turns: string[], caseId: string, ctx?: RunCtx) =>
    toSeq(await call<Raw>('POST', `/bots/${enc(botId)}/sequences`, { turns, origin: { type: 'evaluasi', case_id: caseId }, ...(ctx?.workflow ? { workflow: ctx.workflow, ...(ctx.stage ? { stage: ctx.stage } : {}), ...(ctx.test_mode ? { test_mode: true } : {}) } : {}) })),
  sequence: async (id: string) => toSeq(await call<Raw>('GET', `/sequences/${enc(id)}`)),
  latestSequence: async (caseId: string): Promise<Sequence | null> => {
    const r = list(await call('GET', `/sequences${q({ case_id: caseId, limit: 1 })}`))
    return r[0] ? toSeq(r[0]) : null
  },
  stopSequence: (id: string) => call<void>('POST', `/sequences/${enc(id)}/stop`),
  stopRun: (id: string) => call<void>('POST', `/runs/${enc(id)}/stop`),
  steerRun: (id: string, text: string) => call<void>('POST', `/runs/${enc(id)}/steer`, { text }),
  approve: (id: string, choice: string) => call<void>('POST', `/runs/${enc(id)}/approval`, { choice }),
  clarify: (id: string, answer: string) => call<void>('POST', `/runs/${enc(id)}/clarify`, { answer }),
  groups: async () => list(await call('GET', '/groups')).map(toGroup),
  createGroup: async (name: string, bot_ids: string[], human_ids?: string[]) =>
    toGroup(await call<Raw>('POST', '/groups', { name, bot_ids, ...(human_ids ? { human_ids } : {}) })),
  patchGroup: async (id: string, p: { name?: string; bot_ids?: string[]; human_ids?: string[] }) => toGroup(await call<Raw>('PATCH', `/groups/${enc(id)}`, p)),
  groupMessages: async (id: string, before?: string) => list(await call('GET', `/groups/${enc(id)}/messages${q({ before, limit: 50 })}`)).map(toGroupMsg),
  groupLive: async (id: string) => {
    const t = (await call<Raw>('GET', `/groups/${enc(id)}/live`)).turn as Raw | null // the bot turn on screen, if any
    return t ? { bot: asStr(t.bot_id), run: asStr(t.run_id) } : null
  },
  sendGroup: async (id: string, text: string, mode: 'queue' | 'steer', kb_items?: string[]) => {
    const r = await call<Raw>('POST', `/groups/${enc(id)}/messages`, { text, mode, ...(kb_items?.length ? { kb_items } : {}) })
    return { message: toGroupMsg(r.message ?? {}), queued: r.queued === true }
  },
  deleteGroup: (id: string) => call<void>('DELETE', `/groups/${enc(id)}`),
  steerGroupMessage: (id: string, messageId: string) => call<void>('POST', `/groups/${enc(id)}/messages/${enc(messageId)}/steer`),
  cancelGroupMessage: (id: string, messageId: string) => call<void>('DELETE', `/groups/${enc(id)}/messages/${enc(messageId)}/queued`),
  stopGroup: (id: string) => call<void>('POST', `/groups/${enc(id)}/stop`),
  approvePlan: async (gid: string, messageId: string) => toPlanState(await call<Raw>('POST', `/groups/${enc(gid)}/plans/${enc(messageId)}/approve`)),
  cancelPlan: async (gid: string, messageId: string) => toPlanState(await call<Raw>('POST', `/groups/${enc(gid)}/plans/${enc(messageId)}/cancel`)),
  revisePlan: (gid: string, messageId: string, feedback: string) => call<void>('POST', `/groups/${enc(gid)}/plans/${enc(messageId)}/revise`, { feedback }),
  tasksBoard: async (f: TaskFilter) => toTaskBoard(await call<Raw>('GET', `/tasks/board${q({ agent: f.agent, group: f.group, archived: f.archived ? 1 : undefined })}`)),
  task: async (id: string) => toTaskDetail(await call<Raw>('GET', `/tasks/${enc(id)}`)),
  createTask: async (b: TaskInput) => toTaskDetail(await call<Raw>('POST', '/tasks', b)),
  editTask: async (id: string, b: Partial<TaskInput>) => toTaskDetail(await call<Raw>('PATCH', `/tasks/${enc(id)}`, b)),
  taskVerb: async (id: string, verb: string, body: { text?: string; note?: string; to?: string } = {}) => toTaskDetail(await call<Raw>('POST', `/tasks/${enc(id)}/${verb}`, body)),
  commentTask: async (id: string, text: string) => toTaskDetail(await call<Raw>('POST', `/tasks/${enc(id)}/comments`, { text })),
  schedules: async () => list(await call('GET', '/schedules')).map(toSchedule),
  createSchedule: async (b: ScheduleInput) => toSchedule(await call<Raw>('POST', '/schedules', b)),
  scheduleAction: async (id: string, what: 'pause' | 'resume') => toSchedule(await call<Raw>('POST', `/schedules/${enc(id)}/${what}`)),
  deleteSchedule: (id: string) => call<void>('DELETE', `/schedules/${enc(id)}`),
  usage: async (s: Scope): Promise<Usage> => {
    const u = await call<Usage>('GET', `/usage${q({ ...s })}`)
    return { ...u, turns: u.turns.map((t) => ({ ...t, created_at: epoch(t.created_at) })) }
  },
  usageMonth: () => call<MonthUsage>('GET', '/usage'),
  // R1
  artifacts: async (f: { bot_id?: string; session_id?: string; limit?: number }) =>
    toAttachments(await call('GET', `/artifacts${q({ limit: 50, ...f })}`)), // session_id: proposed (gap G1)
  artifactBlob: (id: string, thumb = false): Promise<Blob> =>
    blobFetch(`/artifacts/${enc(id)}${thumb ? '?thumb=1' : ''}`, 'Berkas ini sudah tidak tersedia.'), // ?thumb=1: proposed; on 404 the card uses the original file
  artifactLink: (id: string) => call<{ url: string; expires_at: string }>('POST', `/artifacts/${enc(id)}/link`), // proposed (gap G2): signed URL, 5 minutes, for <video>/<audio>
  // R5
  skillFiles: async (slug: string): Promise<SkillFileList> => {
    const r = await call<Raw>('GET', `/agents/${enc(slug)}/skill-files`)
    return { items: list(r).map(toSkillFile), can_edit: typeof r.can_edit === 'boolean' ? r.can_edit : null }
  },
  skillFile: async (slug: string, name: string) => toSkillFileDetail(await call<Raw>('GET', `/agents/${enc(slug)}/skill-files/${enc(name)}`)),
  createSkillFile: async (slug: string, b: { category?: string; content: string }) => toSkillFile(await call<Raw>('POST', `/agents/${enc(slug)}/skill-files`, b)),
  saveSkillFile: async (slug: string, name: string, content: string) => toSkillFile(await call<Raw>('PUT', `/agents/${enc(slug)}/skill-files/${enc(name)}`, { content })),
  setSkillFileEnabled: (slug: string, name: string, enabled: boolean) => call<void>('PUT', `/agents/${enc(slug)}/skill-files/${enc(name)}/enabled`, { enabled }),
  deleteSkillFile: (slug: string, name: string) => call<void>('DELETE', `/agents/${enc(slug)}/skill-files/${enc(name)}`),
  restoreSkillFile: (slug: string, name: string, version_id: string) => call<void>('POST', `/agents/${enc(slug)}/skill-files/${enc(name)}/restore`, { version_id }),
  // R4
  aiAccounts: async (): Promise<AiAccounts> => toAiAccounts(await call<Raw>('GET', '/ai-accounts')),
  saveAiKey: (p: AiProviderId, api_key: string) => call<{ status: 'ok'; last4: string }>('POST', `/ai-accounts/${enc(p)}`, { api_key }),
  testAiAccount: (p: AiProviderId) => call<{ status: 'ok' | 'invalid' }>('POST', `/ai-accounts/${enc(p)}/test`),
  removeAiAccount: (p: AiProviderId) => call<void>('DELETE', `/ai-accounts/${enc(p)}`),
  openrouterStart: () => call<{ url: string }>('GET', '/ai-accounts/openrouter/start'),
  // R3
  telegram: async (slug: string): Promise<TelegramInfo> => toTelegram(await call<Raw>('GET', `/agents/${enc(slug)}/telegram`)),
  telegramStart: async (slug: string): Promise<TelegramPairing> => toPairing(await call<Raw>('POST', `/agents/${enc(slug)}/telegram/start`)),
  telegramToken: (slug: string, token: string) => call<unknown>('POST', `/agents/${enc(slug)}/telegram/token`, { token }),
  telegramAllowed: (slug: string, user_ids: string[]) => call<unknown>('PUT', `/agents/${enc(slug)}/telegram/allowed`, { user_ids: user_ids.map(Number) }),
  telegramDisconnect: (slug: string) => call<void>('DELETE', `/agents/${enc(slug)}/telegram`),
  // R2 (connectStart / disconnect / connections already exist and now accept 'instagram' | 'canva')
  socialPosts: async (f: { platform?: 'instagram'; limit?: number } = {}) => list(await call('GET', `/social/posts${q({ limit: 20, ...f })}`)).map(toSocialPost), // proposed (gap G9)
  // Output (K1): endpoint yang sama dengan api.artifacts, dengan filter dan halaman
  outputs: async (f: OutputFilter = {}): Promise<OutputPage> =>
    toOutputPage(await call<Raw>('GET', `/artifacts${q({ bot_id: f.bot_id, type: f.type, before: f.before, limit: f.limit ?? 24 })}`)),
  // Handover (K3)
  conversations: async (f: { state?: HandoverState | 'open'; bot_id?: string; before?: string; limit?: number } = {}): Promise<ConversationPage> =>
    toConversationPage(await call<Raw>('GET', `/conversations${q({ channel: 'whatsapp', state: f.state, bot_id: f.bot_id, before: f.before, limit: f.limit ?? 30 })}`)),
  conversation: async (id: string) => toConversation(await call<Raw>('GET', `/conversations/${enc(id)}`)),
  conversationMessages: async (id: string, before?: string): Promise<ConversationMessagePage> => {
    const r = await call<Raw>('GET', `/conversations/${enc(id)}/messages${q({ before, limit: 50 })}`)
    return { items: list(r).map(toConversationMessage), next: typeof r?.next === 'string' && r.next ? r.next : null }
  },
  takeOver: async (id: string) => toConversation(await call<Raw>('POST', `/conversations/${enc(id)}/takeover`)),
  handBack: async (id: string) => toConversation(await call<Raw>('POST', `/conversations/${enc(id)}/return`)),
  usageBots: (period: 'month' | 'all') => call<BotUsage[]>('GET', `/usage/bots${q({ period })}`),
  thinking: async (s: Scope): Promise<Thought[]> =>
    list(await call('GET', `/thinking${q({ ...s })}`)).map((r) => ({
      run_id: asStr(r.run_id),
      bot_id: asStr(r.bot_id),
      status: asStr(r.status),
      created_at: epoch(r.created_at),
      seconds: typeof r.seconds === 'number' ? r.seconds : undefined,
      reasoning: asStr(r.reasoning),
    })),
  evaluations: async (): Promise<Evaluation[]> => list(await call('GET', '/evaluations')).map(toEval),
  evaluationSummary: async (): Promise<EvalSummary> => {
    const r = await call<Raw>('GET', '/evaluations/summary')
    return {
      cases: list(r.cases).map((c) => ({ case_id: asStr(c.case_id), verdict: c.verdict === 'pass' || c.verdict === 'blocked' ? c.verdict : 'fail' })),
      counts: { pass: asNum(r.counts?.pass), fail: asNum(r.counts?.fail), blocked: asNum(r.counts?.blocked) },
      total_evaluations: asNum(r.total_evaluations),
      dimensions: Object.fromEntries(Object.entries((r.dimensions ?? {}) as Raw).map(([k, v]) => [k, { avg: typeof v?.avg === 'number' ? v.avg : null, n: asNum(v?.n) }])),
      latest_at: epoch(r.latest_at),
    }
  },
  saveEvaluation: async (b: EvalInput, id?: string) => toEval(await call<Raw>(id ? 'PATCH' : 'POST', id ? `/evaluations/${enc(id)}` : '/evaluations', b)),
  activity: async (f: { bot?: string; status?: string; before?: string; session_id?: string; group_id?: string; limit?: number }) => list(await call('GET', `/activity${q({ limit: 100, ...f })}`)).map(toActivity),
}

// ---- SSE ----
// EventSource cannot send an Authorization header, and the BFF now refuses anonymous streams. This reader
// speaks the same protocol over fetch (event:/data:/retry:, keepalive comments) with the bearer token.
// It reconnects every 3 s like EventSource did; `onState('retry')` fires on every error so the UI can show
// "Menyambung ulang…". Returns a function that closes it for good.
export type SseState = 'open' | 'retry'
export function subscribe(path: string, on: Record<string, (data: Raw) => void>, onState?: (s: SseState) => void): () => void {
  // Dev only: /events also carries the sample handover ping. The import rides beside the real stream and a
  // production build folds the condition to false, so mock-api.ts never ships.
  let offMock = () => {}
  let mockDead = false
  if (import.meta.env.VITE_MOCK_API === '1' && path === '/events') {
    void import('./mock-api').then((m) => {
      if (!mockDead) offMock = m.mockEvents(on)
    })
  }
  // Dev only: /demo runs stream from memory; the prefix check is synchronous, the import is not.
  if (import.meta.env.VITE_MOCK_API === '1' && path.startsWith('/runs/mock-')) {
    let off = () => {}
    let dead = false
    void import('./mock-api').then((m) => {
      if (!dead) off = m.mockSubscribe(path, on, onState)
    })
    return () => {
      dead = true
      off()
    }
  }
  let closed = false
  let timer = 0
  let ctrl: AbortController | null = null

  const dispatch = (frame: string) => {
    let event = 'message'
    const data: string[] = []
    for (const line of frame.split(/\r?\n/)) {
      if (!line || line.startsWith(':')) continue // keepalive comment
      if (line.startsWith('event:')) event = line.slice(6).trim()
      else if (line.startsWith('data:')) data.push(line.slice(5).replace(/^ /, ''))
    }
    if (!data.length) return
    let payload: Raw
    try {
      payload = JSON.parse(data.join('\n')) as Raw
    } catch {
      return // partial frame
    }
    on[event]?.(payload)
  }

  const open = async () => {
    if (closed) return
    let token = ''
    try {
      token = localStorage.getItem('pegawai_ai_token') ?? ''
    } catch {
      /* private mode: the stream will be refused, and the login screen is the right place */
    }
    ctrl = new AbortController()
    try {
      const res = await fetch(BASE + path, {
        headers: token ? { Authorization: `Bearer ${token}` } : undefined,
        signal: ctrl.signal,
        cache: 'no-store',
      })
      if (res.status === 401) {
        onState?.('retry')
        endSession(token)
        return // the app is going back to login; do not reconnect as an anonymous reader
      }
      if (!res.ok || !res.body) throw new Error(`stream ${res.status}`)
      onState?.('open')
      const reader = res.body.getReader()
      const decoder = new TextDecoder()
      let buf = ''
      while (!closed) {
        const { done, value } = await reader.read()
        if (done) break
        buf += decoder.decode(value, { stream: true })
        for (;;) {
          const end = /\r?\n\r?\n/.exec(buf)
          if (!end) break
          dispatch(buf.slice(0, end.index))
          buf = buf.slice(end.index + end[0].length)
        }
      }
      if (closed) return
      throw new Error('stream closed')
    } catch {
      if (closed || ctrl?.signal.aborted) return
      onState?.('retry')
      timer = window.setTimeout(() => void open(), 3000)
    }
  }

  void open()
  return () => {
    mockDead = true
    offMock()
    closed = true
    window.clearTimeout(timer)
    ctrl?.abort()
  }
}

// Aplikasi (apps.py): Hermes connector catalog and built-in skills per agent
export interface HermesApp {
  id: string
  name: string
  category: string
  category_name: string
  description: string
  status: 'connected' | 'not_connected'
  accounts: string[]
  technical: boolean
}
export interface AppsCatalog {
  categories: { id: string; name: string }[]
  apps: HermesApp[]
}
export interface Skill {
  name: string
  label: string
  description: string
  enabled: boolean
  technical: boolean
}
export interface AgentSkills {
  id: string
  name: string
  ok: boolean
  skills: Skill[]
}

export const usageOf = (u: Raw | undefined) => ({ input: asNum(u?.input_tokens ?? u?.prompt_tokens), output: asNum(u?.output_tokens ?? u?.completion_tokens) })
