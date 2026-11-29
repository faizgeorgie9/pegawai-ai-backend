// Regression test for the TaskPanel file list (code review bd17731): a run that finishes while the panel is
// open must have its files read again. The old guard keyed only on the task id, so the finished run was never
// re-read and "Berkas hasil" never appeared until the panel was reopened.
import { act, render, screen } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import type * as BffModule from './bff'
import type { Attachment, TaskDetail } from './bff'
import TaskPanel from './TaskPanel'
import { flush } from './test/helpers'

const h = vi.hoisted(() => ({ task: vi.fn(), run: vi.fn() }))

vi.mock('./bff', async (importOriginal) => {
  const actual = await importOriginal<typeof BffModule>()
  return { ...actual, api: { ...actual.api, task: h.task, run: h.run } }
})

vi.mock('./data', () => ({ useData: () => ({ bots: [] }) }))

// The result renderer is not under test here; loading react-markdown only slows the suite down.
vi.mock('./rich', () => ({ Md: () => null }))

vi.mock('./adminMode', async (importOriginal) => {
  const actual = await importOriginal<typeof import('./adminMode')>()
  return { ...actual, useAdminMode: () => false }
})

const task = (status: string, runStatus: string): TaskDetail => ({
  id: 'task-1',
  title: 'Buat katalog',
  column: 'running',
  status,
  kind: 'task',
  priority: 0,
  assignee: { kind: 'bot', id: 'bot-1', name: 'Rian', color: 'amber' },
  parent: null,
  scheduled_at: 0,
  block_kind: '',
  outcome: null,
  line: 'Pegawai sedang mengerjakan tugas ini.',
  cost: null,
  estimated: false,
  link: '',
  children_done: 0,
  children_total: 0,
  primary: null,
  more: [],
  body: '',
  result: '',
  attempts: 1,
  source: '',
  editable: false,
  comments: [],
  events: [],
  runs: [{ id: 'run-1', status: runStatus, at: 1_700_000_000, cost: null }],
  children: [],
  attachments: [],
})

const file: Attachment = { id: 'att-1', name: 'laporan.pdf', mime: 'application/pdf', bytes: 100, url: '' }

beforeEach(() => {
  h.task.mockResolvedValueOnce(task('running', 'running')).mockResolvedValue(task('done', 'done'))
  h.run.mockResolvedValueOnce({ attachments: [] }).mockResolvedValue({ attachments: [file] })
})

describe('TaskPanel while a run finishes', () => {
  it('re-reads the newest run when its status changes and shows the new files', async () => {
    vi.useFakeTimers()
    render(<TaskPanel id="task-1" edit={false} ask={() => undefined} onChanged={() => undefined} onClose={() => undefined} />)
    await flush()

    expect(screen.getByText('Buat katalog')).toBeTruthy()
    expect(h.run).toHaveBeenCalledTimes(1) // files read once while the run still had none
    expect(screen.queryByText('laporan.pdf')).toBeNull()

    // The 4 s poll reports the run as done; the effect must fetch that run again.
    await act(async () => {
      await vi.advanceTimersByTimeAsync(4_000)
    })
    await act(async () => {
      await vi.advanceTimersByTimeAsync(0)
    })

    expect(h.task).toHaveBeenCalledTimes(2)
    expect(h.run).toHaveBeenCalledTimes(2)
    expect(screen.getByText('Berkas hasil')).toBeTruthy()
    expect(screen.getByText('laporan.pdf')).toBeTruthy()
  })
})
