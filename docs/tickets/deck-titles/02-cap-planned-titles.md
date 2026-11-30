# 02: Planned and content titles cap at 60 characters on a word

**What to build:** Planned-slide titles and content titles in a built outline are at most 60 characters and never end mid-word. The planning prompt states the limit.

**Blocked by:** 01 (both touch `pipeline.py`; order keeps the diff reviewable)

**Status:** ready-for-agent

- [ ] No planned or content title in `outline_from_fill` output is longer than 60 characters
- [ ] No such title ends mid-word
- [ ] `plan_prompt` contains "60 characters or fewer"

Files: `src/nexuusbot/presentations/pipeline.py` (`plan_prompt`, title sites at :516 and :530, one shared helper and constant).
