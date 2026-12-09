// FE: the menu's Admin group. "Buat konten" is the business's own screen; "Alat admin" and the tools behind it
// belong to the Pegawai AI team (me.user.platform_admin), so an owner never sees that row.
import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { AdminNav } from './App'

describe('Menu > Admin', () => {
  it('offers an owner their marketing screen, not Alat admin', () => {
    render(<AdminNav routeName="home" platform={false} />)

    expect(screen.getByRole('link', { name: 'Buat konten' })).toBeTruthy()
    expect(screen.queryByRole('link', { name: 'Alat admin' })).toBeNull()
  })

  it('offers the platform team Alat admin, marked as the open section on its tools', () => {
    render(<AdminNav routeName="uji" platform />)

    const alat = screen.getByRole('link', { name: 'Alat admin' })
    expect(alat.getAttribute('href')).toBe('#/alat-admin')
    expect(alat.getAttribute('aria-current')).toBe('page')
  })
})
