// The BFF may still answer GET /templates with the old five-field shape while K8 is rolled out. Those rows are
// builtin employees, never packages, and their package-only fields stay empty instead of breaking the screens.
import { afterEach, describe, expect, it, vi } from 'vitest'
import { api } from './bff'

const answer = (body: unknown) => new Response(JSON.stringify(body), { status: 200, headers: { 'Content-Type': 'application/json' } })

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('GET /templates normalisation', () => {
  it('reads the old shape as a builtin employee', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        answer([
          {
            id: 'rian',
            name: 'Rian',
            role: 'Copywriting Specialist',
            team: 'marketing',
            color: 'amber',
            description: 'Menulis naskah dan caption.',
          },
        ]),
      ),
    )
    const [t] = await api.templates()
    expect(t).toMatchObject({
      id: 'rian',
      kind: 'builtin',
      code: 'rian',
      title: 'Copywriting Specialist',
      division: null,
      skills: [],
      fields: [],
      approvals: [],
      human_only: [],
      knowledge: { allowed: [], denied: [] },
      tools_unavailable: [],
    })
  })

  it('keeps the package fields the BFF sends', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        answer([
          {
            id: 'CS-01',
            kind: 'package',
            name: 'Layanan pelanggan',
            role: 'Layanan pelanggan',
            team: 'Layanan pelanggan',
            code: 'CS-01',
            division: { id: 'layanan-pelanggan', name: 'Layanan pelanggan' },
            title: 'Layanan pelanggan',
            summary: 'Menjawab pertanyaan pelanggan.',
            skills: [{ name: 'customer-inquiry-answer', title: 'Jawab pertanyaan', description: 'Menjawab.' }],
            fields: [{ key: 'kanal_pelanggan', label: 'Kanal pelanggan', help: '', default: 'WhatsApp' }],
            channels: ['whatsapp', 'telegram'],
            schedules: [{ id: 'rekap_harian_cs', title: 'Rekap harian', when: 'Setiap hari 20.00' }],
            approvals: ['Memutuskan retur'],
            human_only: ['Mengirim uang'],
            knowledge: { allowed: ['FAQ'], denied: ['Laporan keuangan'] },
            model_tier: 'balanced',
            tools_unavailable: ['Pelacakan kurir'],
          },
        ]),
      ),
    )
    const [t] = await api.templates()
    expect(t.kind).toBe('package')
    expect(t.fields[0]).toMatchObject({ key: 'kanal_pelanggan', default: 'WhatsApp' })
    expect(t.approvals).toEqual(['Memutuskan retur'])
    expect(t.knowledge.denied).toEqual(['Laporan keuangan'])
  })

  it('turns a {{var}} default into a plain hint, never braces the owner would see', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        answer([
          {
            id: 'OPS-02',
            kind: 'package',
            fields: [{ key: 'pic_gudang', label: 'Penanggung jawab gudang', help: '', default: '{{kontak_eskalasi}}' }],
          },
        ]),
      ),
    )
    const [t] = await api.templates()
    expect(t.fields[0].default).toBe('kontak eskalasi')
  })
})
