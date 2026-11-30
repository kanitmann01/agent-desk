# 036-4: Delete the second kit

**What to build:** Once every product surface renders in the SPA shell, delete what only
existed for the server-rendered duplicate: the server view markup for migrated surfaces,
the kit helpers that mimicked React components, and the duplicated stylesheet blocks that
no remaining page uses. Keep the Python endpoints, the shell's minimal bundle-absent
fallback (a clear page, not a full UI), the tokens, and the pages that are genuinely not
product surfaces (health, licensing, error pages). The design-language note records the
single-kit rule, and a test guards against reintroducing server-rendered product markup.

**Build in:** the deletion (server view modules and their tests, the unused STYLES blocks,
the kit helpers with no callers), the thin bundle-absent fallback, the updated
design-language note, and a guard test that fails when a product URL ships server-rendered
product markup again.

**Blocked by:** 036-1, 036-2, 036-3.

- [ ] No migrated URL serves server-rendered product markup when the bundle exists.
- [ ] With the bundle absent, each product URL serves the clear fallback page.
- [ ] The stylesheet no longer carries the duplicated blocks; the tokens and shared rules
      remain; the text-fit and tokens tests pass against the one sheet.
- [ ] A guard test fails if a migrated surface's view module or its style block returns.
- [ ] Full local gate passes; evidence: the fallback page and one migrated surface, under
      `docs/evidence/2026-11-29-one-surface/`.
