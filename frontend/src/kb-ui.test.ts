import { describe, expect, it } from 'vitest'
import { sheetTables } from './kb-ui'

describe('sheetTables', () => {
  it('joins the blocks of each sheet into one table without the repeated headings', () => {
    const t = sheetTables(
      'Lembar: Kas (baris 1-3)\nTanggal | Jumlah\nSenin | 10\nSelasa | 20\n\nLembar: Kas (baris 4-5)\nTanggal | Jumlah\nRabu |\n| 40\n\nLembar: Gaji (baris 1-1)\nAni | 5',
    )
    expect(t).toEqual([
      { title: 'Kas', more: false, rows: [['Tanggal', 'Jumlah'], ['Senin', '10'], ['Selasa', '20'], ['Rabu', ''], ['', '40']] },
      { title: 'Gaji', more: false, rows: [['Ani', '5']] },
    ])
  })

  it('caps a long sheet and says so, and leaves other text alone', () => {
    const [t] = sheetTables('Lembar: A (baris 1-300)\n' + Array.from({ length: 300 }, (_, i) => `x${i} | ${i}`).join('\n')) ?? []
    expect(t.rows).toHaveLength(200)
    expect(t.more).toBe(true)
    expect(sheetTables('Lembaran biasa\n\nLembar: bukan tabel')).toBeNull()
  })
})
