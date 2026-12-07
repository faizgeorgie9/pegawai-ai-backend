# Agent rules (pegawai-ai-backend)

## UI work: use the design skill by default
Any task that creates, changes, audits or reviews UI (`frontend/**`, screenshots, layout, styling) MUST first read the `design-taste-frontend` skill (`skill://design-taste-frontend`, its `SKILL.md` plus `references/system.md`, `motion.md`, `cards.md`, `icons.md`, `layout-v4.md`) and apply it.

How it applies to this product (a logged-in app for non-technical Indonesian business owners, not a marketing site):
- Apply: one system (one button pair, one card style, one radius scale, one link look), equal content edges, nothing overlapping/cut/spilling at any width, real full-colour app icons, the hover/press/focus layer, text contrast, no jargon, honest states.
- Do not apply: marketing-page structure (hero, one section per screen, photographs, shader effects, moments, scenes, dealt palettes). Keep the app's own tokens in `frontend/src/styles.css` (DM Sans, light/dark).
- Verify with real screenshots at 1440x900, 1024x768, 768x1024 and 390x844, light and dark, plus an automated overlap/overflow check; the skill's `check.mjs`/`consistency.mjs` findings about overlap, spill, edges, buttons, cards and contrast count as failures.
