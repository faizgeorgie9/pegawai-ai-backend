import { defineConfig, loadEnv } from 'vite'
import type { Plugin, ProxyOptions } from 'vite'
import type { ServerResponse } from 'node:http'
import react from '@vitejs/plugin-react'
import { compression } from 'vite-plugin-compression2'

// The two faces the first screen uses: Fraunces for headings and Karla for body. Both are variable files in
// public/fonts, so one preload per family covers every weight. The hook writes them with the configured base.
function preloadFonts(): Plugin {
  let base = '/'
  const files = ['karla-latin.woff2', 'fraunces-latin.woff2']
  return {
    name: 'pegawai-preload-fonts',
    apply: 'build',
    configResolved(config) {
      base = config.base
    },
    transformIndexHtml: {
      order: 'post',
      handler(html) {
        const links = files
          .map((file) => `    <link rel="preload" href="${base}fonts/${file}" as="font" type="font/woff2" crossorigin>`)
          .join('\n')
        return html.replace('</head>', `${links}\n  </head>`)
      },
    },
  }
}

// The browser only talks to /bff/api/... (bff-spec section 9). This dev/preview proxy strips the /bff prefix, forwards to
// the BFF on 127.0.0.1:8090 and adds the shared key. The key has no VITE_ prefix and is never passed to `define`,
// so it cannot reach browser code. Hermes keys live in bff/.env and the browser never sees a Hermes URL.
export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '')
  const key = env.BFF_API_KEY
  // The mock API answers the new endpoints in `npm run dev:mock` only; a production build must never
  // ship it, because the flag also decides which code the compiler keeps.
  if (mode === 'production' && env.VITE_MOCK_API === '1') throw new Error('VITE_MOCK_API=1 dilarang pada build produksi')
  const proxy = {
    '/bff': {
      target: 'http://127.0.0.1:8090',
      changeOrigin: true,
      timeout: 0, // SSE streams stay open
      proxyTimeout: 0,
      rewrite: (path: string) => path.replace(/^\/bff/, ''),
      configure(p) {
        p.on('proxyReq', (req) => {
          if (key) req.setHeader('X-Pegawai-AI-Key', key)
        })
        p.on('error', (_err, _req, res) => {
          const r = res as ServerResponse
          if (!r.headersSent) r.writeHead(502, { 'Content-Type': 'application/json' })
          r.end(JSON.stringify({ error: 'Layanan belum bisa dihubungi. Coba lagi sebentar lagi.' }))
        })
      },
    } satisfies ProxyOptions,
    '/output': {
      target: 'http://127.0.0.1:8090',
      changeOrigin: true,
    } satisfies ProxyOptions,
    '/images': {
      target: 'http://127.0.0.1:8090',
      changeOrigin: true,
    } satisfies ProxyOptions,
  }
  return {
    base: './',
    plugins: [
      react(),
      preloadFonts(),
      // Pre-compress at build time so nginx serves .gz/.br straight from disk (gzip_static) without per-request CPU.
      // Files below 1 KB gain nothing and keep chunked encoding; images and fonts are already compressed by format.
      compression({ algorithms: ['gzip', 'brotliCompress'], threshold: 1024 }),
    ],
    server: { proxy },
    preview: { proxy },
    build: {
      // Off on purpose: maps are not shipped, and nginx returns 404 for *.map anyway. Turn on `hidden` only when an
      // error reporter needs symbolised stacks, and keep the nginx block in vps/nginx-pegawai-ai.conf.
      sourcemap: false,
      // Vendor chunks shared by every page. Rolldown 1.x names this option `codeSplitting`
      // (`advancedChunks` is its deprecated former name); `manualChunks` does not exist here.
      rolldownOptions: {
        output: {
          codeSplitting: {
            groups: [
              { name: 'react', test: /node_modules[\\/](react|react-dom|scheduler)[\\/]/ },
              {
                name: 'markdown',
                test: /node_modules[\\/](react-markdown|remark-[^\\/]+|mdast-[^\\/]+|micromark[^\\/]*|unified|unist-[^\\/]+|hast-[^\\/]+|vfile[^\\/]*|property-information|hast-util-[^\\/]+|mdast-util-[^\\/]+|micromark-[^\\/]+|unist-util-[^\\/]+|bail|ccount|character-entities[^\\/]*|comma-separated-tokens|decode-named-character-reference|devlop|escape-string-regexp|estree-[^\\/]+|html-url-attributes|inline-style-parser|is-plain-obj|longest-streak|markdown-table|space-separated-tokens|stringify-entities|style-to-[^\\/]+|trim-lines|trough|zwitch|@ungap[\\/][^\\/]+)[\\/]/,
              },
              { name: 'qr', test: /node_modules[\\/]uqr[\\/]/ },
              // The shell's own helpers are used by the entry and by every page chunk. One shared chunk
              // compresses far better than one file per module, and keeps the entry chunk to its wiring.
              { name: 'shell', test: /src[\\/](data|ui-basic|ai-alive|ui|rupiah|features|handover|actions|adminMode|motion)\.(tsx?|ts)$/ },
            ],
          },
        },
      },
    },
  }
})
