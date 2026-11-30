# The counter: every audit pointer, 91 rows

The metric for spec 037. One row per pointer from the Grok audit ("A harsh manager's grade for Nexuus Bot 0.1.1", main at `97d148cc`, re-verified on `9a449ff8`).

A row closes only when its test or recorded proof is on the integration branch. Inherited means the fix was already on main when the spec was written, from the post-audit `fix/feedback-2026-11-29` batch; it is not credited to this wave. Open means the named ticket owns it.

**Counter: closed by spec 037: 43 / 91. Closed by spec 036 (merged to main, verified here): 5 / 91. Closed by spec 038: 31 / 91. Dropped by owner decision: 1. Inherited: 11. Open and assigned: 0. Unassigned: 0.**

## Inherited: fixed on main after the audit, before this wave (11). Not this wave's work.

| # | Pointer | Proof |
|---|---|---|
| 4 | 401 page points to a shortcut that does not exist | Start links survive restarts (`tests/test_server_auth.py`) |
| 20 | Tracker Continue disabled with no hint | `InstanceWalk.tsx:340` |
| 22 | Tracker card titled with the internal id "main" | `runtime.py:878` (inferred) |
| 24 | Accept gives no confirmation | "The card was accepted." (`tests/test_ui_feedback.py`) |
| 25 | Dismiss gives no confirmation | Notice with Undo |
| 37 | Rename and Delete unlabelled | `AssistantApp.tsx:109` |
| 56 | Mail empty state has no link | `mail_view.py:39` |
| 74 | Activity opens with different chrome | `audit_view.py:92` |
| 80 | Widget menu overlaps its button | `pages.py:118` |
| 82 | Collapsed rail has no labels | `app.py:1929` |
| 87 | "She said the renewals..." | `insight/press.py:43` |

## 037-1 Workbook Open never dead-ends (landed, `a8a7a285`)

| # | Pointer | Status | Proof |
|---|---|---|---|
| 10 | Workbook Open is a dead end with no fallback | Closed by 037-1 | `tests/test_server_excel_api.py`; `test_a_broken_picker_answers_503_with_its_code_and_sentence` (a picker that cannot open answers 503 with its code and the server's sentence; only a real cancel is 200 with a null path) |

## 037-2 Tracker setup tells the truth (landed, `bc535ebc`)

| # | Pointer | Status | Proof |
|---|---|---|---|
| 19 | Tracker modal offers only the first sheet | Closed by 037-2 | `bc535ebc`; `offers every sheet and reads Moves through the preview probe` |
| 21 | Second click silently swaps Value and accepts text | Closed by 037-2 | `bc535ebc`; `refuses a text column for Value twice and keeps the prior mapping`, `continues only when ready and names the missing column` |
| 23 | Unstyled native file input | Closed by 037-2 | `bc535ebc`; `uses the house file control, not the native input` |

## 037-3 Remove client themes (dropped by owner decision)

The Coforge and Momentuum Blue themes are the owner's own company themes, not client assets, so they stay in the public tree. The removal commit `0ed927ed` is reverted on this branch; the theme switcher, both themes, the Montserrat font and the Settings Appearance card are back.

| # | Pointer | Status | Proof |
|---|---|---|---|
| 79 | Client themes in the public repo | Dropped by owner decision | Not a client asset: the themes are the owner's company themes. No fix needed. |

## 037-4 One workbook across the desk (landed, `8a8cf4c8`)

| # | Pointer | Status | Proof |
|---|---|---|---|
| 11 | Two workbook concepts (tracker reads its own) | Closed by 037-4 | `8a8cf4c8`; `test_a_tracker_connect_ticks_the_workbook_step_and_names_one_path`; browser walk 8/8, "Your workbook changed: pipeline.xlsx" |
| 51 | No real card from real behaviour | Closed by 037-4 | `8a8cf4c8`; `test_a_workbook_change_after_a_tracker_connect_lands_one_card`; browser walk 8/8, "Your workbook changed: pipeline.xlsx" |

## 037-5 The Ask bar shows its answer (landed, `b4073409`)

| # | Pointer | Status | Proof |
|---|---|---|---|
| 12 | Ask bar answer not shown | Closed by 037-5 | `b4073409`; `shows a successful answer directly after the command bar, before the grid, and focuses it`, `shows a failed ask in the same place with Retry and Copy details` |

## 037-6 Inbox and calendar actions speak (landed, `76138dad`)

| # | Pointer | Status | Proof |
|---|---|---|---|
| 26 | Snooze gives no confirmation | Closed by 037-6 | `76138dad`; `test_a_snooze_says_when_the_card_returns_without_script`, `test_a_one_hour_snooze_names_its_return_time_without_script` |
| 27 | Empty "Ask for more info" is raw JSON 400 | Closed by 037-6 | `76138dad`; `test_an_empty_more_info_is_refused_inline_without_script` |
| 28 | "Ask for more info" with text shows no reply | Closed by 037-6 | `76138dad`; `test_more_info_with_text_confirms_and_shows_it_on_the_card_without_script` |
| 29 | No "add your AI key" prompt without a key | Closed by 037-6 | `76138dad`; `test_drafting_a_reply_without_an_ai_key_names_the_key_and_links_it` |
| 60 | Calendar buttons give no feedback | Closed by 037-6 | `76138dad`; `test_the_calendar_fetch_now_button_confirms_without_script` |

## 037-7 Errors stay inside the app (landed, `029f0175`)

| # | Pointer | Status | Proof |
|---|---|---|---|
| 61 | Bad calendar file shows a parser trace | Closed by 037-7 | `029f0175`; `test_path_set_rejects_bad_choices_with_honest_causes` |
| 90 | 404 has no nav and no way home | Closed by 037-7 | `029f0175`; `test_the_404_keeps_the_shell_and_a_home_link` |
| 91 | Server header does not say Nexuus Bot | Closed by 037-7 | `029f0175`; `test_the_http_server_header_names_the_product` |

## 037-8a-1 The screen tells the truth (landed, `7c61d550`)

| # | Pointer | Status | Proof |
|---|---|---|---|
| 1 | README says `python` | Closed by 037-8a-1 | `7c61d550`; `test_the_quick_start_is_one_python3_recipe_matching_agent_setup`, `test_the_readme_documents_the_data_folder_override` |
| 2 | Two install recipes | Closed by 037-8a-1 | `7c61d550`; `test_the_quick_start_is_one_python3_recipe_matching_agent_setup` |
| 5 | No live key check | Closed by 037-8a-1 | `7c61d550`; `test_saving_a_key_checks_it_against_the_model_before_storing_it` |
| 6 | Keychain copy contradicts itself | Closed by 037-8a-1 | `7c61d550`; `test_one_keychain_sentence_on_a_machine_with_a_keychain`, `test_one_keychain_sentence_on_a_machine_without_a_keychain` |
| 7 | Environment key shows NONE SAVED | Closed by 037-8a-1 | `7c61d550`; `test_an_environment_key_is_in_use_in_settings_and_never_none_saved` |
| 8 | Get started never ticks | Closed by 037-8a-1 | `7c61d550`; `ticks the Get started strip at once when the tracker connects a workbook` |
| 9 | No first-run wizard | Closed by 037-8a-1 | `7c61d550`; `ticks the Get started strip at once when the tracker connects a workbook`, `test_an_environment_key_is_in_use_in_settings_and_never_none_saved` |

## 037-8a-2 Sample data tells the truth (landed, `616fc8ec`)

| # | Pointer | Status | Proof |
|---|---|---|---|
| 13 | Sample tile 13:53, clock 01:06 | Closed by 037-8a-2 | `616fc8ec`; `shows the seeded meeting at the calendar time and never invents a second one` |
| 14 | Same meeting 04:06 and 03:06 | Closed by 037-8a-2 | `616fc8ec`; `shows the seeded meeting at the calendar time and never invents a second one` |
| 15 | "0 of 3 sources live" beside sample rows | Closed by 037-8a-2 | `616fc8ec`; `counts sample sources as sample instead of zero live` |
| 16 | Page watch shows a diff it cannot read | Closed by 037-8a-2 | `616fc8ec`; `never shows a sample watch diff the desk says it cannot read` |
| 17 | Pipeline headline "101 Rows" | Closed by 037-8a-2 | `616fc8ec`; `never prints the workbook row count as the pipeline headline` |
| 18 | Digest loses its SAMPLE tag | Closed by 037-8a-2 | `616fc8ec`; `shows the seeded meeting at the calendar time and never invents a second one` |
| 49 | "Memory is empty" under a saved fact | Closed by 037-8a-2 | `616fc8ec`; `keeps the Forget control in step with the facts, never an empty claim` |

## 037-8a-3 Copy and small controls stop pretending (landed, `f689f074`)

| # | Pointer | Status | Proof |
|---|---|---|---|
| 35 | New chat makes an empty thread each click | Closed by 037-8a-3 | `f689f074`; `reuses the one empty chat instead of creating another` (`frontend/src/test/assistant-surface.test.tsx`) |
| 36 | Chips fill a disabled input | Closed by 037-8a-3 | `f689f074`; `disables the starter prompts with the composer and they cannot fill it` (`frontend/src/test/assistant-surface.test.tsx`) |
| 81 | Focus ring on a heading at load | Closed by 037-8a-3 | `f689f074`; `test_a_heading_focused_on_load_has_no_ring_while_keyboard_focus_keeps_one` |
| 84 | "model on" beside "AI key" | Closed by 037-8a-3 | `f689f074`; `test_the_press_refusals_use_your_ai_and_never_model_on` |
| 85 | The word "degraded" on screen | Closed by 037-8a-3 | `f689f074`; `test_the_press_refusals_use_your_ai_and_never_model_on`, `tests/test_copy_terms.py` |
| 86 | Error with an unlinked URL | Closed by 037-8a-3 | `f689f074`; `test_the_base_url_refusals_never_show_a_bare_url` |
| 88 | "Contacts example.com" | Closed by 037-8a-3 | `f689f074`; `tests/test_copy_terms.py` |
| 89 | Mix of desk, agent, Nexuus Bot, AgentDesk | Closed by 037-8a-3 | `f689f074`; `tests/test_copy_terms.py` |

## 037-8b Settings surface truth (landed via 036-1)

Verified on the live React Settings surface, `frontend/src/settings/SettingsApp.tsx` and `frontend/src/settings/sections/YourAI.tsx`; the old text remains only in the bundle-absent server fallback, which is not the live surface.

| # | Pointer | Status | Proof |
|---|---|---|---|
| 70 | "More options" labels overlap fields | Closed by 036-1 (verified) | `#509`; `YourAI.tsx`: More options is a disclosure whose labels sit above their fields; no overlap |
| 71 | Edit controls are not buttons | Closed by 036-1 (verified) | `#509`; `YourAI.tsx`: Edit controls are Buttons with accessible names |
| 72 | Advanced shows developer side-car text | Closed by 036-1 (verified) | `#509`; `YourAI.tsx`: no side-car developer text on the surface |
| 73 | Long Outlook instruction walls | Closed by 036-1 (verified) | `#509`; live surface: no Outlook instruction wall, no step list |
| 83 | "Your tools" tab stays highlighted | Closed by 036-1 (verified) | `#509`; `SettingsApp.tsx`: Activity marks itself; one owner for the current tab |

## 037-9 Decks never ship placeholders (landed, `f45585a2`)

| # | Pointer | Status | Proof |
|---|---|---|---|
| 38 | 10 of 17 slides are placeholders | Closed by 037-9 | `f45585a2`; `test_a_recorded_bad_fill_names_the_slide_and_writes_no_placeholder`, `test_a_body_shaped_table_reply_is_accepted` |
| 39 | Title overlaps the first bullet | Closed by 037-9 | `f45585a2`; `test_a_long_title_is_clamped_to_the_recipe_limit_and_named` |
| 43 | No regenerate one slide | Closed by 038-3 | `189af15c`; `test_a_redo_rewrites_the_deck_in_its_own_run_folder` |
| 44 | Feedback form under a failed run | Closed by 037-9 | `f45585a2`; `test_a_run_that_delivered_nothing_shows_no_feedback_form` |

## 037-10 Memory write gate (landed, `21002b87`)

| # | Pointer | Status | Proof |
|---|---|---|---|
| 45 | Junk facts auto-saved | Closed by 037-10 | `21002b87`; `test_a_refused_email_request_saves_no_fact`, `test_a_generic_definition_saves_no_fact` |
| 46 | Junk facts cited in deck and worksheet runs | Closed by 037-10 | `21002b87`; `test_a_worksheet_brief_after_junk_attempts_names_no_junk_source` |
| 47 | Preference saved in the third person | Closed by 037-10 | `21002b87`; `test_a_stated_preference_is_saved_in_the_first_person` |

## Wave 2: the agent feels alive

| # | Pointer | Status | Proof |
|---|---|---|---|
| 31 | No streaming, no Stop | Closed by 038-1 | `72e2b080`; `test_the_stream_asks_for_streamed_deltas_and_yields_them_as_they_arrive`, `test_stopping_the_stream_drops_late_text_and_keeps_the_question` |
| 32 | No tool steps | Closed by 038-1 | `72e2b080`; `shows the read steps before the answer and the sources under it, live` |
| 33 | No citations | Closed by 038-1 | `72e2b080`; `shows the read steps before the answer and the sources under it, live` |
| 34 | No approval gate on a send | Closed by 038-2 | `e7cddb1f`; `test_a_send_request_files_one_card_with_the_recipient_and_the_draft`, `test_accepting_a_proposed_send_stages_it_once_and_dismissing_stages_nothing`, `test_a_send_request_files_a_card_and_streams_no_email_text` |
| 40 | 100 s behind "Building..." with no steps | Closed by 038-3 | `189af15c`; `test_the_deck_form_answers_before_the_fill_and_its_phase_advances` |
| 41 | Topic and recipe reset after the run | Closed by 038-3 | `189af15c`; `test_the_topic_and_recipe_survive_the_run` |
| 42 | One variant only | Closed by 038-3 | `189af15c`; `test_one_fill_renders_both_declared_looks` |

## Wave 3: it learns you

| # | Pointer | Status | Proof |
|---|---|---|---|
| 30 | Outcomes do not tune suggestions | Closed by 038-4 | `50fce912`; `test_two_dismissals_of_one_reason_rank_its_next_card_below_an_untouched_one`, `test_an_accept_raises_its_reason_above_an_untouched_one` |
| 48 | Saved preference not applied | Closed by 038-5 | `9fbbad9c`; `test_a_saved_short_bullets_preference_changes_the_next_reply`, `test_a_reply_names_the_fact_it_used_and_both_actions_save`, `test_the_streamed_reply_carries_the_fact_it_used`, `names the fact it used and offers Correct and Forget through the memory routes` |
| 50 | "Learned from 0 interactions" | Closed by 038-6 | `aeb6f53d`; `test_the_learned_line_counts_every_interaction_kind`, `test_a_source_retest_leaves_a_notice_naming_what_the_person_did` |
| 52 | Nothing refers to what you just did | Closed by 038-6 | `aeb6f53d`; `test_the_notice_names_the_last_action_with_its_reason_and_source`, `test_a_notice_older_than_yesterday_is_not_offered`, `test_a_source_retest_leaves_a_notice_naming_what_the_person_did` |
| 53 | No visible self-heal with diff and rollback | Closed by 038-8 | `23c55b07`; `test_a_fix_shows_its_change_and_undo_in_activity`, `test_a_staged_update_shows_its_diff_and_roll_back`, `test_roll_back_is_hidden_when_no_earlier_version_exists` |
| 54 | No offer to save a repeated workflow | Closed by 038-7 | `ea28a6fc`; `test_three_similar_asks_propose_exactly_once`, `test_three_similar_asks_propose_from_normal_use_without_the_endpoint` |
| 55 | Day 2 does not reference day 1 | Closed by 038-6 | `aeb6f53d`; `test_the_second_day_names_yesterdays_action_and_shows_yesterdays_digest` |

## Wave 4: it connects and proves it

| # | Pointer | Status | Proof |
|---|---|---|---|
| 3 | No Linux launcher | Closed by 038-13 | `5178fa83`; `test_agent_desk_sh_names_the_product`, `test_agent_desk_sh_mirrors_the_macos_launcher` |
| 57 | Mail cannot be enabled without a folder | Closed by 038-10 | `6c8868c8`; `test_sample_data_then_mail_on_files_the_sample_digest_in_one_click`, `test_mail_on_then_sample_data_files_the_sample_digest_in_one_click` |
| 58 | Calendar not in the rail | Closed by 038-9 | `a8ee89b1`; `test_ics_upload_connects_the_calendar_without_onedrive`, `test_a_bad_ics_upload_answers_one_plain_sentence`, `test_onedrive_is_offered_only_on_windows` |
| 59 | Linux defaults to a OneDrive path | Closed by 038-9 | `a8ee89b1`; `test_ics_upload_connects_the_calendar_without_onedrive`, `test_a_bad_ics_upload_answers_one_plain_sentence`, `test_onedrive_is_offered_only_on_windows` |
| 62 | No .ics upload | Closed by 038-9 | `a8ee89b1`; `test_ics_upload_connects_the_calendar_without_onedrive`, `test_a_bad_ics_upload_answers_one_plain_sentence`, `test_onedrive_is_offered_only_on_windows` |
| 63 | No Configure action | Closed by 038-12 | `74123f28`; `test_installed_summary_says_when_a_plugin_has_settings`, `offers Configure only where the plugin has settings` |
| 64 | Roll back offered with no earlier version | Closed by 038-12 | `74123f28`; `test_rollback_is_offered_only_with_a_prior_version` |
| 65 | "Verified" beside "unsigned" | Closed by 038-12 | `74123f28`; `test_verified_requires_a_signature_and_a_known_builder` |
| 66 | Re-test leaves the validator at "Not checked" | Closed by 038-12 | `74123f28`; `test_retest_runs_the_validator_and_shows_its_new_result` |
| 67 | "Up to date" while disabled | Closed by 038-12 | `74123f28`; `never says Up to date while the plugin is disabled` |
| 68 | "Attention" unexplained; pilot hint | Closed by 038-12 | `74123f28`; `explains an attention state that names no cause` |
| 69 | Placeholder art, fake meters, empty categories | Closed by 038-12 | `74123f28`; `test_catalog_names_only_categories_that_have_plugins`, `offers only the categories the catalog has plugins in` |
| 75 | registry.read and old rows flood Activity | Closed by 038-11 | `8cb866f6`; `test_the_default_view_hides_the_quiet_rows_with_a_count`, `test_the_show_link_brings_the_quiet_rows_back` |
| 76 | Activity does not show what was sent | Closed by 038-11 | `8cb866f6`; `test_an_outbound_call_stores_and_reveals_exactly_what_was_sent` |
| 77 | No filters or search | Closed by 038-11 | `8cb866f6`; `test_search_narrows_the_trail` |
| 78 | Tiny inner scrollbars | Closed by 038-11 | `8cb866f6`; `test_the_trail_has_one_scroller` |
