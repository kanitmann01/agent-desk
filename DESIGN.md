---
version: 3
name: Nexuus Bot
description: One bento language, one theme. Near-black canvas by default, 1px rules, Geist and Geist Mono, one accent doing all the pointing.
themes:
  unkey:
    scheme: dark
    canvas: "#060609"
    surface: "#0C0C0F"
    rule: "#26272A"
    text: "#FBFBFB"
    muted: "#8E8E93"
    accent: "#E1F56A"
typography:
  words: Geist
  numerals: Geist Mono, tabular
  greeting: 40px
  figure: 56px
rounded:
  card: 8px
  control: 6px
  inner: 4px
  pill: 6px
spacing:
  rail: 200px
  content: 1200px
  rhythm: 28px 36px 60px
elevation: none
---

# Nexuus Bot

The desk is a quiet instrument, dark by default: near-black canvas, 1px rules, one accent doing all the pointing. Hierarchy comes from spacing, weight and a four-level ink ramp, never from shadow or glass. The work is louder than the chrome. `docs/design-language.md` is the full statement of this system; `frontend/src/test/tokens.test.ts` enforces it.

## Rules

- Components read only the semantic tokens (canvas, surface, rule, text, muted, accent, focus, heading and their derived steps). No component carries a hex.
- The public tree ships one theme, Unkey (default, dark), with the dot cell texture and the one radial light on the hero. Settings offers no theme control. A private install may add a theme through the overlay hook below.
- Geist for words, Geist Mono tabular for every compared value. The greeting is 40px, the one dashboard figure is 56px, and nothing else is bigger. No `clamp()`.
- Concentric radii: cards 8px, controls 6px, inner wells 4px, pill 6px. No shadow at rest and none on hover.
- A 200px word rail beside a 1200px content column on a 28/36/60px rhythm. The shell is the face's one home: one component draws the rail and its face on every page, and every wait lights it. The only places without a face are the phone strip, the procedural dialogs (consent, uninstall, rollback, purge, memory removal) and the plugin wizard's focused no-rail shell; the two working dialogs mount their own face and the rail face hides while they hold it.
- Motion is 120ms on color and background only; `prefers-reduced-motion` freezes it to instant.
- Focus is always visible; every icon-only control carries an accessible name.
- No gradients (except that one monochrome hero light), no glass, no blur, no glow, no text shadows, no emoji in chrome, no filled icon tiles, and none of the recorded dark-glass drift palette.

## Private theme overlay

The public repo names no client. A private install can add a theme without changing the tracked tree: `theme-boot.js` reads `/static/theme-overlay.json`, which the server serves from `AGENTDESK_THEME_OVERLAY` when set, otherwise from `theme-overlay.json` in the data folder (`AGENTDESK_DATA`). The file is optional; when it is absent or invalid the one public theme stands.

```json
{
  "id": "private",
  "tokens": {
    "--canvas": "#101014",
    "--accent": "#8AB4F8"
  }
}
```

The loader accepts an `id` of letters, digits and hyphens (1 to 40 characters) and token names that start with `--`; it injects the tokens under `:root[data-theme="private"]` and applies that id after paint. It is one loader, `frontend/public/theme-boot.js`, copied byte for byte into `src/nexuusbot/server/pages.py`. Keep client assets and names outside this repo.

