# MVP: one manager's morning

This is the definition of done. The desk is one screen for one manager. If a change does not help one of these eight steps, it is not work.

Run the fast check: `python tests/browser/demo_readiness.py` must print `METRIC ready=28` with zero FAIL.

Run the browser walk:

```bash
uv run --no-project --with playwright --with openpyxl --with keyring \
    --with cryptography python tests/browser/walk.py
```

It must pass all eight steps and write screenshots and JSON to `.scratch/defluff-hermes-2026-11-28/proof/walk/`.

## The eight steps

1. **Fresh desk** (2 minutes). Launch on an empty data folder. The dashboard shows the Get started strip with three steps (AI, workbook, Connect Outlook), the sample offer, and nothing reading "connected". No console errors.
2. **Sample data** (1 minute). Click "Try it with sample data". Four labelled suggestion cards land in the Inbox, every origin line starts "Sample data:", and the sample workbook and calendar land in the sample folder.
3. **Add the AI** (2 minutes). Settings, key form first. Save the key and model. The strip marks the step done and Settings agrees. The mock endpoint stands in for automation.
4. **Connect the workbook** (2 minutes). The strip's workbook step: pick the sample workbook through the file dialog, upload it, or type its path; a dialog that cannot open offers the upload and the path. The Sales card says "First snapshot taken."
5. **See the 24-hour delta** (1 minute). Append one row to the sample workbook, press Retest on the Sales card, and the added row appears as the last-24-hour delta.
6. **Today's commitment** (1 minute). The Digest lists today's item from the sample calendar, with its time and room.
7. **Ask one question** (2 minutes). Ask one question about the pipeline from the bar above the grid. One answer comes back; sources show when the endpoint provides them.
8. **Dismiss and close the loop** (2 minutes). Dismiss one sample suggestion card in the Inbox. It leaves the list and stays dismissed after a restart. The Activity trail shows the decision, and the dashboard says what the desk learned.

The target is under 10 minutes on a warm machine. The first run may take longer.

## What is not in the walk

Anything not on this list is not work for the next two weeks. Marketplace and Studio are out of scope. The ticketed shell, face, presentation and bug work belongs to its cluster. No new route, nav item, card or control without asking.

## Proof

Each walk run writes a screenshot and a JSON assertion per step. A step without proof did not happen. The proof folder is outside the repo, under `.scratch/defluff-hermes-2026-11-28/proof/`.

`docs/PRD.md` stays as background. This file is the scope boundary until the walk passes.
