// Regression test for CS-01 (code review bd17731): two skill rows can be changed at once, so only the newest
// list read may replace the screen. A late reply must not show a switch the BFF already saved as off.
import { act, fireEvent, render, screen } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import type * as BffModule from './bff'
import type { SkillFile, SkillFileList } from './bff'
import { CustomSkills } from './custom-skills'
import { deferred } from './test/helpers'

const h = vi.hoisted(() => ({
  skillFiles: vi.fn(),
  setSkillFileEnabled: vi.fn(),
  flash: vi.fn(),
}))

vi.mock('./bff', async (importOriginal) => {
  const actual = await importOriginal<typeof BffModule>()
  return {
    ...actual,
    api: {
      ...actual.api,
      skillFiles: h.skillFiles,
      setSkillFileEnabled: h.setSkillFileEnabled,
    },
  }
})

vi.mock('./data', () => ({ useData: () => ({ flash: h.flash }) }))

vi.mock('./adminMode', async (importOriginal) => {
  const actual = await importOriginal<typeof import('./adminMode')>()
  return { ...actual, useAdminMode: () => false }
})

const skill = (name: string, enabled: boolean): SkillFile => ({
  name,
  title: '',
  description: '',
  category: 'khusus',
  bytes: 128,
  updated_at: 1_700_000_000,
  scan: 'safe',
  enabled,
  source: 'user',
  can_edit: null,
})

const list = (balasan: boolean, jadwal: boolean): SkillFileList => ({
  items: [skill('balasan-cepat', balasan), skill('jadwal-otomatis', jadwal)],
  can_edit: true,
})

beforeEach(() => {
  h.setSkillFileEnabled.mockResolvedValue(undefined)
  h.skillFiles.mockResolvedValueOnce(list(true, false))
})

describe('CustomSkills list reads', () => {
  it('keeps the newest list when an older read lands late', async () => {
    const older = deferred<SkillFileList>()
    const newer = deferred<SkillFileList>()
    h.skillFiles.mockReturnValueOnce(older.promise).mockReturnValueOnce(newer.promise)

    render(<CustomSkills slug="rian" canEdit />)
    const balasan = await screen.findByRole('switch', { name: 'Aktifkan Balasan cepat' })
    const jadwal = screen.getByRole('switch', { name: 'Aktifkan Jadwal otomatis' })
    expect((balasan as HTMLInputElement).checked).toBe(true)
    expect((jadwal as HTMLInputElement).checked).toBe(false)

    // Two rows change while only their own row is disabled; each change starts its own list read.
    fireEvent.click(balasan)
    fireEvent.click(jadwal)
    await act(async () => {
      await Promise.resolve()
      await Promise.resolve()
    })
    expect(h.skillFiles).toHaveBeenCalledTimes(3)

    // The newest read (both saved states) lands first, then the older snapshot arrives late.
    await act(async () => {
      newer.resolve(list(false, true))
      await newer.promise
    })
    expect((screen.getByRole('switch', { name: 'Aktifkan Balasan cepat' }) as HTMLInputElement).checked).toBe(false)
    expect((screen.getByRole('switch', { name: 'Aktifkan Jadwal otomatis' }) as HTMLInputElement).checked).toBe(true)

    await act(async () => {
      older.resolve(list(true, false))
      await older.promise
    })
    // The stale snapshot must not resurrect the old switches.
    expect((screen.getByRole('switch', { name: 'Aktifkan Balasan cepat' }) as HTMLInputElement).checked).toBe(false)
    expect((screen.getByRole('switch', { name: 'Aktifkan Jadwal otomatis' }) as HTMLInputElement).checked).toBe(true)
  })
})

describe('CustomSkills 30-item limit', () => {
  const many = (source: SkillFile['source']): SkillFileList => ({
    items: Array.from({ length: 30 }, (_, i) => ({ ...skill(`cara-kerja-${i}`, true), source })),
    can_edit: true,
  })

  it('ignores read-only package templates when deciding the list is full', async () => {
    h.skillFiles.mockReset()
    h.skillFiles.mockResolvedValueOnce(many('template'))
    render(<CustomSkills slug="siti" canEdit />)
    expect(((await screen.findByRole('button', { name: 'Tambah cara kerja' })) as HTMLButtonElement).disabled).toBe(false)
    expect(screen.queryByText(/Batas 30 cara kerja/)).toBeNull()
  })

  it('disables adding at 30 instructions the owner wrote', async () => {
    h.skillFiles.mockReset()
    h.skillFiles.mockResolvedValueOnce(many('user'))
    render(<CustomSkills slug="siti" canEdit />)
    expect(((await screen.findByRole('button', { name: 'Tambah cara kerja' })) as HTMLButtonElement).disabled).toBe(true)
    expect(screen.getByText(/Batas 30 cara kerja buatan Anda/)).toBeTruthy()
  })
})

// K8: a package employee ships read-only builtin skills. They sit in their own list, never as a switch,
// and they do not count as one of the owner's 30 instructions.
describe('CustomSkills package skills', () => {
  it('lists builtin skills read-only beside the editable ones', async () => {
    h.skillFiles.mockReset()
    h.skillFiles.mockResolvedValue({
      items: [
        {
          ...skill('jawab-pertanyaan', true),
          name: 'customer-inquiry-answer',
          title: 'Jawab pertanyaan pelanggan',
          description: 'Menjawab pertanyaan pelanggan dari info usaha.',
          source: 'builtin',
          can_edit: false,
        },
        skill('balasan-cepat', true),
      ],
      can_edit: true,
    })

    render(<CustomSkills slug="cs-01-mock" canEdit />)

    expect(await screen.findByRole('heading', { name: 'Kemampuan bawaan' })).toBeTruthy()
    // The plain title leads the row; the short plain description follows. Never the raw folder name or SKILL.md prose.
    expect(screen.getByText('Jawab pertanyaan pelanggan')).toBeTruthy()
    expect(screen.getByText('Menjawab pertanyaan pelanggan dari info usaha.')).toBeTruthy()
    expect(screen.getByText('Tidak bisa diubah')).toBeTruthy()
    // The builtin skill has no switch; the owner's own skill still does.
    expect(screen.queryByRole('switch', { name: 'Aktifkan Customer inquiry answer' })).toBeNull()
    expect(screen.getByRole('switch', { name: 'Aktifkan Balasan cepat' })).toBeTruthy()
    expect(screen.getByRole('button', { name: 'Lihat' })).toBeTruthy()
  })
})
