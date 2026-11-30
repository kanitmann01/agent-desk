# 01: Empty instruction from a form post redirects with a notice

Depends on: nothing.

Change: in `_inbox_more_info`, an empty or missing instruction from a form post redirects to `/inbox` with an alert notice. JSON keeps the 400 with the same body.

Acceptance: a form post with `instruction=` returns 303 to `/inbox?...notice=...`, not a JSON page. The JSON 400 test in `tests/test_inbox_approvals.py` still passes.
