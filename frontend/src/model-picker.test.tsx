// FE: the brand-first model picker. Step one is a brand with its real mark; step two is exactly three recommended
// models for that brand plus a quiet, searchable full list. No tier word is ever shown; a model the plan does not
// cover stays visible but disabled with the package that unlocks it; a model outside the list stays as "Model khusus".
import { fireEvent, render, screen, within } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import type { ModelBrand, ModelChoices, ModelOption } from './bff'
import { ModelPicker, formatModelName, modelChoiceLabel } from './ui-extra'

const opt = (
  name: string,
  brand: string,
  logo: string,
  tier: ModelOption['tier'],
  allowed = true,
  locked = '',
): ModelOption => {
  const provider = brand === 'Claude' ? 'anthropic' : brand === 'Gemini' ? 'gemini' : 'opencode-zen'
  const model = name.toLowerCase().replace(/[^a-z0-9]+/g, '-')
  return { provider, brand, logo, model, key: `${provider}|${model}`, name, tier, allowed, locked_reason: locked }
}

const deepseek = [
  opt('DeepSeek V4.1 Flash', 'DeepSeek', 'deepseek', 'fast'),
  opt('DeepSeek V4 Pro', 'DeepSeek', 'deepseek', 'balanced'),
  opt('DeepSeek R1', 'DeepSeek', 'deepseek', 'advanced'),
]
const claude = [
  opt('Claude Haiku 5.5', 'Claude', 'claude', 'fast'),
  opt('Claude Sonnet 5.5', 'Claude', 'claude', 'balanced'),
  opt('Claude Opus 5.5', 'Claude', 'claude', 'advanced', false, 'Tersedia di paket Bisnis'),
]
const gemini = [
  opt('Gemini 3.8 Flash', 'Gemini', 'gemini', 'fast'),
  opt('Gemini 4 Argon', 'Gemini', 'gemini', 'balanced'),
  opt('Gemini 2.5 Pro', 'Gemini', 'gemini', 'advanced', false, 'Tersedia di paket Bisnis'),
]
const brands: ModelBrand[] = [
  { brand: 'DeepSeek', logo: 'deepseek', recommended: deepseek, models: deepseek },
  { brand: 'Claude', logo: 'claude', recommended: claude, models: claude },
  { brand: 'Gemini', logo: 'gemini', recommended: gemini, models: gemini },
]
const choices: ModelChoices = { models: [...deepseek, ...claude, ...gemini], brands, default_model: deepseek[0].key }

async function openClaude(value = claude[1].key, onChange: (v: string) => void = () => {}) {
  render(<ModelPicker value={value} onChange={onChange} choices={choices} summaryName="Siti" />)
  fireEvent.click(screen.getByRole('button', { name: /Claude Sonnet 5.5/ }))
  return screen.getByRole('dialog')
}

describe('ModelPicker', () => {
  it('starts with the brand of the current model, its real mark, and exactly three recommendations', async () => {
    const dialog = await openClaude()

    expect(screen.getByRole('button', { name: 'Claude' }).getAttribute('aria-pressed')).toBe('true')
    expect(within(dialog).getByRole('img', { name: 'Claude' })).toBeTruthy()
    expect(within(dialog).getByRole('button', { name: 'DeepSeek' })).toBeTruthy()
    expect(within(dialog).getByRole('button', { name: 'Gemini' })).toBeTruthy()

    const recs = [...dialog.querySelectorAll('.model-rec')]
    expect(recs.map((b) => b.querySelector('.model-rec-name')?.textContent)).toEqual([
      'Claude Haiku 5.5',
      'Claude Sonnet 5.5',
      'Claude Opus 5.5',
    ])
    expect(recs).toHaveLength(3)
    expect(recs[1].getAttribute('aria-pressed')).toBe('true')
  })

  it('never shows a tier word, and a locked card is disabled with the package that unlocks it', async () => {
    const dialog = await openClaude()

    expect(within(dialog).queryByText(/Cepat & hemat|Seimbang|Paling pintar/)).toBeNull()
    const locked = within(dialog).getByRole('button', { name: /Claude Opus 5.5/ }) as HTMLButtonElement
    expect(locked.disabled).toBe(true)
    expect(within(dialog).getByText('Tersedia di paket Bisnis')).toBeTruthy()
  })

  it('switches to another brand and reports the chosen "provider|model" key', async () => {
    const onChange = vi.fn()
    render(<ModelPicker value="" onChange={onChange} choices={choices} />)
    fireEvent.click(screen.getByRole('button', { name: 'Bawaan' }))

    fireEvent.click(screen.getByRole('button', { name: 'DeepSeek' }))
    fireEvent.click(screen.getByRole('button', { name: 'DeepSeek V4 Pro' }))
    expect(onChange).toHaveBeenCalledWith('opencode-zen|deepseek-v4-pro')
    expect(screen.getByRole('button', { name: 'DeepSeek' }).getAttribute('aria-pressed')).toBe('true')
  })

  it('opens the quiet full list with a search field that filters the brand’s models', async () => {
    const dialog = await openClaude()
    fireEvent.click(within(dialog).getByRole('button', { name: 'Lihat semua model Claude (3)' }))

    const search = within(dialog).getByLabelText('Cari model Claude') as HTMLInputElement
    expect(within(dialog).getByText('3 model')).toBeTruthy()
    fireEvent.change(search, { target: { value: 'opus' } })
    const list = dialog.querySelector('.model-list') as HTMLElement
    expect(within(list).getByRole('button', { name: /Claude Opus 5.5/ })).toBeTruthy()
    expect(within(list).queryByRole('button', { name: /Claude Haiku 5.5/ })).toBeNull()
    expect(within(dialog).getByText('1 dari 3')).toBeTruthy()

    fireEvent.change(search, { target: { value: 'tidak ada' } })
    expect(within(dialog).getByText('Tidak ada model yang cocok. Coba kata lain.')).toBeTruthy()
  })

  it('keeps a model outside the list as "Model khusus" with its real formatted name', async () => {
    render(<ModelPicker value="vendor|claude-fable-6" onChange={() => {}} choices={choices} />)
    fireEvent.click(screen.getByRole('button', { name: /Model khusus · Claude Fable 6/ }))

    expect(screen.getByText('Model khusus saat ini')).toBeTruthy()
    expect(screen.getByText('Claude Fable 6')).toBeTruthy()
    expect(modelChoiceLabel(choices, 'vendor|claude-fable-6')).toBe('Model khusus · Claude Fable 6')
    expect(modelChoiceLabel(choices, claude[1].key)).toBe('Claude Sonnet 5.5')
    expect(modelChoiceLabel(choices, '')).toBe('Bawaan')
  })

  it('shows the plain summary line and offers the account default without a tier word', async () => {
    const onChange = vi.fn()
    const dialog = await openClaude(claude[1].key, onChange)
    expect(within(dialog).getByText(/Siti memakai/).textContent).toBe('Siti memakai Claude Sonnet 5.5')

    fireEvent.click(within(dialog).getByRole('button', { name: 'Pakai model bawaan' }))
    expect(onChange).toHaveBeenCalledWith('')
  })

  it('in a table cell it is one compact control with its own screen-reader name', async () => {
    render(<ModelPicker compact label="Model AI Rian" value={deepseek[0].key} onChange={() => {}} choices={choices} />)
    const trigger = screen.getByRole('button', { name: 'Model AI Rian: DeepSeek V4.1 Flash' })
    expect(trigger).toBeTruthy()
    expect(screen.queryByText('Model AI Rian')).toBeNull() // no visible label inside the row
    fireEvent.click(trigger)
    expect(screen.getByRole('dialog', { name: 'Pilih model ai rian' })).toBeTruthy()
  })

  it('cannot be opened while the catalog loads or when the caller disables it', () => {
    const { rerender } = render(<ModelPicker value="" onChange={() => {}} choices={null} />)
    expect((screen.getByRole('button', { name: /Memuat pilihan model/ }) as HTMLButtonElement).disabled).toBe(true)

    rerender(<ModelPicker value="" onChange={() => {}} choices={choices} disabled />)
    expect((screen.getByRole('button') as HTMLButtonElement).disabled).toBe(true)
  })
})

describe('formatModelName', () => {
  it('formats the real ids the same way the BFF does', () => {
    expect(formatModelName('deepseek-v4.1-flash')).toBe('DeepSeek V4.1 Flash')
    expect(formatModelName('anthropic/claude-sonnet-5.5')).toBe('Claude Sonnet 5.5')
    expect(formatModelName('claude-sonnet-5-5')).toBe('Claude Sonnet 5.5')
    expect(formatModelName('gemini-2.5-pro')).toBe('Gemini 2.5 Pro')
    expect(formatModelName('openai/gpt-5.4-mini')).toBe('GPT 5.4 Mini')
    expect(formatModelName('claude-fable-6')).toBe('Claude Fable 6')
  })
})
