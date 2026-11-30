# 02: Sheet select in the tracker setup columns step

**What to build:** when a workbook has two or more sheets, the tracker setup columns step shows one sheet select. Changing it re-requests the existing preview endpoint with `?sheet=` and shows that sheet.

**Blocked by:** 01 (the preview must honour the sheet). Also blocked on Kanit's approval: the replace step needs a change to `frontend/src/components/InstanceWalk.tsx`, which is not in the files this task may touch.

**Status:** blocked (needs approval)

- [ ] The select appears only for two or more sheets.
- [ ] Changing it requests `?sheet=Second` and the grid shows Second.
