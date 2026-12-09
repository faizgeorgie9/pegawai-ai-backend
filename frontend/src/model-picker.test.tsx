// FE: the plan-aware model picker. A model the plan does not cover stays visible, disabled, with the package that
// unlocks it; the tier is said in plain words; the value every screen stores is "provider|model".
import { fireEvent, render, screen } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import type { ModelChoices } from './bff'
import { ModelPicker } from './ui-extra'

const choices: ModelChoices = {
  models: [
    { provider: 'opencode-go', provider_name: 'OpenCode Go', model: 'deepseek-v4.1-flash', key: 'opencode-go|deepseek-v4.1-flash', label: 'DeepSeek V4.1 Flash', tier: 'fast', plain: 'Cepat & hemat', allowed: true, locked_reason: '' },
    { provider: 'anthropic', provider_name: 'Claude (Anthropic)', model: 'claude-opus-4', key: 'anthropic|claude-opus-4', label: 'Claude Opus 4', tier: 'advanced', plain: 'Paling pintar', allowed: false, locked_reason: 'Tersedia di paket Bisnis' },
  ],
  default_model: 'opencode-go|deepseek-v4.1-flash',
}

describe('ModelPicker', () => {
  it('groups by provider, names the tier and disables a model this plan does not cover', () => {
    render(<ModelPicker value="" onChange={() => {}} choices={choices} />)

    expect(screen.getByRole('group', { name: 'OpenCode Go' })).toBeTruthy()
    expect(screen.getByRole('group', { name: 'Claude (Anthropic)' })).toBeTruthy()
    const allowed = screen.getByRole('option', { name: /DeepSeek V4\.1 Flash · Cepat & hemat/ }) as HTMLOptionElement
    expect(allowed.disabled).toBe(false)
    const locked = screen.getByRole('option', { name: /Claude Opus 4 · Paling pintar — Tersedia di paket Bisnis/ }) as HTMLOptionElement
    expect(locked.disabled).toBe(true)
    expect(locked.value).toBe('anthropic|claude-opus-4')
  })

  it('starts on the employee’s own default and reports the chosen "provider|model" key', () => {
    const onChange = vi.fn()
    render(<ModelPicker value="" onChange={onChange} choices={choices} />)

    expect(screen.getByRole('option', { name: 'Bawaan' })).toBeTruthy()
    fireEvent.change(screen.getByRole('combobox'), { target: { value: 'opencode-go|deepseek-v4.1-flash' } })
    expect(onChange).toHaveBeenCalledWith('opencode-go|deepseek-v4.1-flash')
  })

  it('while the catalog loads, and when the caller disables it, the choice cannot be made', () => {
    const { rerender } = render(<ModelPicker value="" onChange={() => {}} choices={null} />)
    expect((screen.getByRole('combobox') as HTMLSelectElement).disabled).toBe(true)
    expect(screen.getByRole('option', { name: 'Memuat pilihan model…' })).toBeTruthy()

    rerender(<ModelPicker value="" onChange={() => {}} choices={choices} disabled />)
    expect((screen.getByRole('combobox') as HTMLSelectElement).disabled).toBe(true)
  })

  it('keeps a stored model the catalog no longer lists instead of silently clearing it', () => {
    render(<ModelPicker value="vendor|model-lama" onChange={() => {}} choices={choices} />)
    expect(screen.getByRole('option', { name: 'model-lama' })).toBeTruthy()
    expect((screen.getByRole('combobox') as HTMLSelectElement).value).toBe('vendor|model-lama')
  })

  it('in a table cell it is one compact control with its own screen-reader name', () => {
    render(<ModelPicker compact label="Model AI Rian" value="opencode-go|deepseek-v4.1-flash" onChange={() => {}} choices={choices} />)
    const select = screen.getByRole('combobox', { name: 'Model AI Rian' }) as HTMLSelectElement
    expect(select.value).toBe('opencode-go|deepseek-v4.1-flash')
    expect(screen.queryByText('Model AI Rian')).toBeNull() // no visible label inside the row
  })
})
