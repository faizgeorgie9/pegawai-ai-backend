import type { AiAccounts } from './bff'

// Route helpers shared by the account picker and the model picker. The old "Tingkat ketelitian" chooser is gone:
// the brand-first ModelPicker now names models directly, so no tier word is offered to the owner.

// Providers whose key works, so an employee can actually run on them. An invalid key is not offered: the row says
// it needs reconnecting, and a model the server would refuse is not a choice worth showing.
export const ownSlugs = (accts: AiAccounts) => accts.providers.filter((p) => p.connected && p.status !== 'invalid').map((p) => p.id)

// GET /models does not always name the default route the same way as the provider list: production returned
// default.provider "opencode" while the only listed provider was "opencode-zen" (live test, 24 Nov 2026), so a plain
// `slug === default.provider` kept no provider and the account filter hid every model (FE-2). Compare normalized
// names and accept a shared prefix.
export const sameRoute = (a: string, b: string) => {
  const x = a.toLowerCase().replace(/[^a-z0-9]/g, '')
  const y = b.toLowerCase().replace(/[^a-z0-9]/g, '')
  return !!x && !!y && (x.startsWith(y) || y.startsWith(x))
}
