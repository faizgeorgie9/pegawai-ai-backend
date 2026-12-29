import { expect, it } from 'vitest'
import { hasLogo } from './app-logos'

// The Hermes catalog as of 29 Dec 2026, plus our own connections. A missing entry shows a letter instead of the brand's logo.
const APPS = ['adobe_marketing_agent_mcp', 'ahrefs_mcp', 'airtable', 'amplitude_mcp', 'apollo', 'asana', 'ashby', 'better_stack_mcp', 'box', 'calendly', 'canva_mcp', 'cashfree_payments_mcp', 'circleback_mcp', 'clickhouse_mcp', 'clickup_mcp', 'cloudflare_mcp', 'coinbase_agents_mcp', 'coinbase_wallet_mcp', 'confluence', 'customerio_mcp', 'datadog_mcp', 'discordbot', 'gmail', 'googlecalendar', 'googledocs', 'googledrive', 'googlesheets', 'googleslides', 'googletasks', 'granola_mcp', 'greptile_mcp', 'higgsfield_mcp', 'intercom_mcp', 'jira', 'linear', 'memelord_mcp', 'metabase', 'mintlify_mcp', 'neon_mcp', 'notion', 'pandadoc_mcp', 'peopledatalabs', 'plaid_mcp', 'plain', 'posthog_mcp', 'pylon_mcp', 'railway', 'ramp_mcp', 'resend_mcp', 'semrush', 'sendgrid', 'sentry_mcp', 'shopify', 'slack', 'statsig_mcp', 'stripe_mcp', 'supabase', 'todoist_mcp', 'turso', 'vercel_mcp', 'wispr_flow_mcp']

it('every app on the Aplikasi page has its own logo', () => {
  expect([...APPS, 'gdrive', 'gmail', 'instagram', 'canva', 'youtube', 'tiktok'].filter((id) => !hasLogo(id))).toEqual([])
})
