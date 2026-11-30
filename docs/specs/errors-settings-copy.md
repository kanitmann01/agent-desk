# Spec: friendly 404 and calendar-upload errors, honest Settings key copy

## Problem Statement

Three places tell the manager the wrong thing. An unknown URL shows a bare
"Nothing here" page with no way back. Uploading a non-JSON file as the calendar
shows a raw Python parser message. In Settings → Your AI, a key supplied by
environment variable shows "NONE SAVED" while the AI works, and the stamp always
claims the key is in the computer's keychain, even on a machine without one.

## Solution

- The unknown-URL page offers a "Back to the dashboard" link.
- A calendar file that does not parse says, in one plain sentence, what to upload.
  The parser exception is logged, not shown.
- Settings → Your AI reads "USING ENVIRONMENT KEY" when the AI is connected
  without a saved connection, and the keychain sentence appears only when a
  keychain is available.

## User Stories

1. As a manager who mistypes a URL, I want a page with a link back to the dashboard, so that I am not stranded.
2. As a manager who uploads the wrong file as my calendar, I want a plain sentence saying what file to upload, so that I know what to do next.
3. As a manager whose AI key comes from an environment variable, I want Settings to say the AI is using that key, so that "NONE SAVED" does not contradict the working AI.
4. As a manager on a machine without a keychain, I want Settings not to claim my key is in the keychain, so that the copy is true.
5. As a manager with a 401 page, I want the page to look exactly as it did, so that the authentication flow is not disturbed.

## Implementation Decisions

- `render_error_page` gains an optional recovery label, defaulting to "Reconnect" so existing output is unchanged.
- The 404 path passes a same-origin recovery link to the dashboard and the label "Back to the dashboard".
- `calendar_document_problem` returns a fixed sentence and logs the underlying exception.
- `YourAI` chooses the stamp from the connected AI state when there are no saved connections, and gates the keychain sentence on keychain availability using the same condition the page already uses for its no-keychain alert.
- No route, nav item, card, control, dependency, store or service is added.
- Auth, 401 and token handling are untouched.

## Testing Decisions

- Server: a request to an unknown path, through the real HTTP harness, returns 404 with the dashboard link. The 401 render is compared with a golden string captured before the change.
- Calendar: non-JSON upload text has no parser wording. Existing calendar tests that assert the phrase "not a calendar document" are affected (see Further Notes).
- Frontend: the YourAI stamp and keychain sentence are asserted with Vitest, using the existing settings document fixture style.

## Out of Scope

- The Marketplace 404 shell.
- 401, auth and token pages.
- Other Settings sections.
- Themes and brand assets.
- Promising ICS or xlsx calendar support.

## Further Notes

The calendar change conflicts with three existing assertions in
`tests/test_server_calendar_api.py` (lines 331, 360, 366) that require the phrase
"not a calendar document". Those tests are not edited under this spec; the
calendar ticket is held until the owner decides how to proceed.
