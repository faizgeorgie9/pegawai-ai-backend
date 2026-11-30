import { defineConfig } from 'vitest/config'

// Separate from vite.config.ts on purpose: the dev/build config stays exactly what ships (proxy, compression,
// chunking), and the test runner only needs jsdom, a setup file and the test glob.
export default defineConfig({
  test: {
    environment: 'jsdom',
    setupFiles: ['./src/test/setup.ts'],
    include: ['src/**/*.test.{ts,tsx}'],
    // Every test owns its mocks and browser state; nothing leaks between files or repeats.
    clearMocks: true,
    restoreMocks: true,
    unstubGlobals: true,
    // A hung component test must fail on its own, not hold the whole run.
    testTimeout: 10_000,
    hookTimeout: 10_000,
  },
})
