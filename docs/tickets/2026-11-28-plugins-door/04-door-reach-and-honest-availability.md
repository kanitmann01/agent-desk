# 034-4: The door on every route, and availability that explains itself

**What to build:** The describe door ("Describe a plugin in plain English") renders on
Find plugins, Search results and every category page, so the wizard is reachable from
wherever the manager is in the Plugins surface. The availability answer carries a reason
beside the flag ("no AI connection saved" or "connection present"), and the door renders
the no-connection case as an honest invitation ("Add an AI connection to fill these in",
deep-linking to the connections settings) with the walk one click away, instead of
silently downgrading. The probe stays read-only and click-time; the offline page
behavior is unchanged.

**Build in:** the availability endpoint (a reason field added, flag contract kept), the
describe-door SPA component (door on the three catalog routes, the invitation branch),
and the component tests plus a harness test for the endpoint shape.

**Blocked by:** None (can start immediately; independent of 034-1..034-3).

**Status:** ready-for-agent

Red-first acceptance criteria:

- [ ] Failing component tests first: the door renders on the search results route and on
      a category route (today only Discover renders it), with the same form post.
- [ ] The availability answer gains a reason value for both connection states; a client
      reading only the flag is unaffected (the flag contract is byte-compatible).
- [ ] The no-connection door click opens the invitation (not the fill dialog), with the
      walk reachable in one click; with a connection, today's fill dialog opens exactly
      as before; a failed probe still submits the plain form.
- [ ] A harness test pins the endpoint shape for both states.
- [ ] The describe-door component tests and the marketplace tests pass; `tsc` clean.
- [ ] Evidence: screenshots of the door on Search results and of the no-connection
      invitation under `docs/evidence/2026-11-28-plugins-door/`.
