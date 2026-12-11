# Brand marks

One self-hosted SVG per tested AI brand, used by the model picker (`src/ui-extra.tsx`, `BrandLogo`) so a chip shows
the real company mark instead of a letter. All are single-path, monochrome marks drawn with `fill="currentColor"`, so
they inherit the app's ink and read in both the light and dark theme.

| File | Brand | Source | Licence |
| --- | --- | --- | --- |
| `deepseek.svg` | DeepSeek | [Simple Icons](https://simpleicons.org/) `siDeepseek` (simple-icons 16.38.0) | CC0 1.0 (the mark remains DeepSeek's trademark) |
| `gemini.svg` | Google Gemini | [Simple Icons](https://simpleicons.org/) `siGooglegemini` | CC0 1.0 (the mark remains Google's trademark) |
| `claude.svg` | Anthropic Claude | [Simple Icons](https://simpleicons.org/) `siAnthropic` | CC0 1.0 (the mark remains Anthropic's trademark) |
| `gpt.svg` | OpenAI GPT | [Iconify `logos` set](https://icon-sets.iconify.design/logos/) `openai-icon` (`@iconify-json/logos` 1.2.20), sourced from OpenAI's official mark | CC0 1.0 (the mark remains OpenAI's trademark) |

The paths were copied from the packages' own SVG data (`simple-icons`'s `path` field and the Iconify `body` field);
no company file is fetched at runtime. Replace a file with a newer official mark by keeping the same file name and
`viewBox` shape; nothing else in the app names an asset.

Brand names are trademarks of their owners. They are shown only to identify the model brand the owner selected.
