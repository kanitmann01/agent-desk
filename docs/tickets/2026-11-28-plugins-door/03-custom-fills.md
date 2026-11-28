# 034-3: Custom fills

**What to build:** Every walk question whose composer can legally honor a typed value
gains a "Something else" answer: a free-text field beside the offered options. That is
the detail question for file sources (a workspace-relative file pattern), the web
address question, and the update question (a schedule). A typed value is checked against
the same bounds the composer already enforces; an illegal value is refused on the page,
in plain language, with the typed text kept so it can be corrected. Legal custom values
flow through the same choice resolution and the same validator as offered options; the
wizard never vouches for its own output.

**Build in:** the wizard view (the walk forms gain the custom input and its refusal
line), the answer path (accepting the custom value when its question offers one), and
the engine (custom value checks with plain-language reasons). Engine, harness and view
tests. No SPA change; the walk is a server-rendered form surface.

**Blocked by:** 034-1 (custom answers only matter on walks that finish).

**Status:** ready-for-agent

Red-first acceptance criteria:

- [ ] Failing view tests first: the file-detail and web-detail and update questions
      render a "Something else" input; the other questions (source, show, look) do not.
- [ ] A legal custom pattern (`reports/*.xlsx`), a legal web address, and a legal typed
      schedule each resolve through choice resolution and build a draft whose permission
      surface is exactly that custom value (the one glob, the one host).
- [ ] An illegal custom value (absolute path, `..`, spaces, non-http scheme, unparseable
      schedule) is refused with a plain-language reason on the page, the typed text kept,
      and nothing built; the refusal is honest (no silent drop, no default substituted).
- [ ] A no-JS form post carries the custom answer and works identically; the JSON
      contract accepts the same fields.
- [ ] The engine, server wizard and wizard view tests pass; the walk-completion property
      from 034-1 still passes.
- [ ] Evidence: a screenshot of a walk with a custom typed pattern refused, and one of a
      legal custom pattern reaching preview, under `docs/evidence/2026-11-28-plugins-door/`.
