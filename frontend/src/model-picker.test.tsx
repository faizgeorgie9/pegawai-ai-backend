// FE: the plan-aware model picker. The BFF sends the short curated list under brand names (provider_name/brand),
// with the technical route only inside the value; a model the plan does not cover stays visible, disabled, with the
// package that unlocks it; a model outside the list stays selectable as "Model khusus".
import { fireEvent, render, screen } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import type { ModelChoices } from './bff'
import { ModelPicker, modelChoiceLabel } from './ui-extra'

const choices: ModelChoices = {
  models: [
    { provider: 'opencode-zen', provider_name: 'DeepSeek', brand: 'DeepSeek', model: 'deepseek-v4.1-flash', key: 'opencode-zen|deepseek-v4.1-flash', label: 'DeepSeek Flash', tier: 'fast', plain: 'Cepat & hemat', allowed: true, locked_reason: '' },
    { provider: 'gemini', provider_name: 'Gemini', brand: 'Gemini', model: 'gemini-3.8-flash', key: 'gemini|gemini-3.8-flash', label: 'Gemini Flash', tier: 'fast', plain: 'Cepat & hemat', allowed: true, locked_reason: '' },
    { provider: 'opencode-zen', provider_name: 'Claude', brand: 'Claude', model: 'anthropic/claude-opus-5.5', key: 'opencode-zen|anthropic/claude-opus-5.5', label: 'Claude Opus', tier: 'advanced', plain: 'Paling pintar', allowed: false, locked_reason: 'Tersedia di paket Bisnis' },
  ],
  default_model: 'opencode-zen|deepseek-v4.1-flash',
}

describe('ModelPicker', () => {
  it('groups by brand, names the tier and disables a model this plan does not cover', () => {
    render(<ModelPicker value="" onChange={() => {}} choices={choices} />)

    expect(screen.getByRole('group', { name: 'DeepSeek' })).toBeTruthy()
    expect(screen.getByRole('group', { name: 'Gemini' })).toBeTruthy()
    expect(screen.getByRole('group', { name: 'Claude' })).toBeTruthy()
    const allowed = screen.getByRole('option', { name: /DeepSeek Flash · Cepat & hemat/ }) as HTMLOptionElement
    expect(allowed.disabled).toBe(false)
    const locked = screen.getByRole('option', { name: /Claude Opus · Paling pintar — Tersedia di paket Bisnis/ }) as HTMLOptionElement
    expect(locked.disabled).toBe(true)
    expect(locked.value).toBe('opencode-zen|anthropic/claude-opus-5.5')
  })

  it('starts on the employee’s own default and reports the chosen "provider|model" key', () => {
    const onChange = vi.fn()
    render(<ModelPicker value="" onChange={onChange} choices={choices} />)

    expect(screen.getByRole('option', { name: 'Bawaan' })).toBeTruthy()
    fireEvent.change(screen.getByRole('combobox'), { target: { value: 'gemini|gemini-3.8-flash' } })
    expect(onChange).toHaveBeenCalledWith('gemini|gemini-3.8-flash')
  })

  it('while the catalog loads, and when the caller disables it, the choice cannot be made', () => {
    const { rerender } = render(<ModelPicker value="" onChange={() => {}} choices={null} />)
    expect((screen.getByRole('combobox') as HTMLSelectElement).disabled).toBe(true)
    expect(screen.getByRole('option', { name: 'Memuat pilihan model…' })).toBeTruthy()

    rerender(<ModelPicker value="" onChange={() => {}} choices={choices} disabled />)
    expect((screen.getByRole('combobox') as HTMLSelectElement).disabled).toBe(true)
  })

  it('keeps a stored model the list no longer offers, in the owner’s words, instead of silently clearing it', () => {
    render(<ModelPicker value="vendor|model-lama" onChange={() => {}} choices={choices} />)
    const custom = screen.getByRole('option', { name: 'Model khusus' }) as HTMLOptionElement
    expect(custom.value).toBe('vendor|model-lama')
    expect((screen.getByRole('combobox') as HTMLSelectElement).value).toBe('vendor|model-lama')
    expect(modelChoiceLabel(choices, 'vendor|model-lama')).toBe('Model khusus')
    expect(modelChoiceLabel(choices, 'opencode-zen|deepseek-v4.1-flash')).toBe('DeepSeek Flash')
    expect(modelChoiceLabel(choices, '')).toBe('Bawaan')
  })

  it('in a table cell it is one compact control with its own screen-reader name', () => {
    render(<ModelPicker compact label="Model AI Rian" value="opencode-zen|deepseek-v4.1-flash" onChange={() => {}} choices={choices} />)
    const select = screen.getByRole('combobox', { name: 'Model AI Rian' }) as HTMLSelectElement
    expect(select.value).toBe('opencode-zen|deepseek-v4.1-flash')
    expect(screen.queryByText('Model AI Rian')).toBeNull() // no visible label inside the row
  })
})
