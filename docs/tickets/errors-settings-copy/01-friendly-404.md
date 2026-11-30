# 01: Unknown URL offers a way back to the dashboard

**What to build:** an unknown address shows the 404 page with a "Back to the dashboard" link to `/`. The 401 page is unchanged byte for byte.

**Blocked by:** None (can start immediately)

**Status:** ready-for-agent

- [ ] GET of an unknown path returns 404 with the link text and href `/`
- [ ] render_error_page with no label renders the same bytes as before
