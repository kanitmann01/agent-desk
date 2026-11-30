# 02: Sheet select in the tracker setup columns step

**What to build:** when a workbook has two or more sheets, the tracker setup columns step shows one sheet select. Changing it re-requests the existing preview endpoint with `?sheet=` and shows that sheet.

**Blocked by:** 01 (the preview must honour the sheet, done in 3b24b258).

**Status:** done

- [x] The select appears only for two or more sheets.
- [x] Changing it requests `?sheet=Second` and the grid shows Second.
