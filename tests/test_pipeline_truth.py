"""Pipeline truth: a new workbook is a new baseline, and insights read the chosen metric."""

import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _path in (str(ROOT / "src"), str(ROOT / "tests")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

from nexuusbot.assistant.context import build_context
from nexuusbot.excel.watcher import Adapters, ExcelWatch
from nexuusbot.insight import workbook
from nexuusbot.insight import press
from nexuusbot.insight.preferences import defaults
from nexuusbot.insight.types import InsightContext
from nexuusbot.plugins.suggest import heuristic


HEADER = ["Deal", "Region", "Stage", "Amount", "Close date"]
REAL_ROWS = [HEADER] + [
    [f"Real deal {index}", "AMER" if index % 2 else "EMEA",
     "Discovery" if index % 2 else "Proposal", float(index + 1), "2027-01-15"]
    for index in range(12)
]
SAMPLE_ROWS = [HEADER] + [
    [f"Sample company {index}", "AMER", "Prospect", 7216250.0, "2026-01-01"]
    for index in range(101)
]


class Clock:
    now = 1_700_000_000.0

    def __call__(self) -> float:
        return self.now


def make_watch(rows_by_path):
    clock = Clock()

    def copy(path):
        return Path(path)

    def parse(path, sheet=None):
        del sheet
        return rows_by_path[str(path)]

    return ExcelWatch(
        sqlite3.connect(":memory:"),
        Adapters(copy_shadow=copy, parse_workbook=parse, clock=clock),
    ), clock


def test_new_workbook_starts_a_data_only_baseline(tmp_path):
    sample = tmp_path / "sample.xlsx"
    real = tmp_path / "real.xlsx"
    watch, clock = make_watch({str(sample): SAMPLE_ROWS, str(real): REAL_ROWS})
    watch.register(str(sample))
    clock.now += 24 * 3600

    result = watch.register(str(real))

    assert result.state == "first"
    assert result.delta is not None
    assert result.delta.added == REAL_ROWS[1:]
    assert result.delta.removed == []
    assert result.rows_seen == 12
    status = watch.status()
    assert status["delta"]["added"] == REAL_ROWS[1:]
    assert status["reference_ts"] is None
    assert "Sample company" not in repr(status)


def test_purging_sample_wiring_cannot_resurrect_its_baseline(tmp_path):
    sample = tmp_path / "sample.xlsx"
    real = tmp_path / "real.xlsx"
    watch, clock = make_watch({str(sample): SAMPLE_ROWS, str(real): REAL_ROWS})
    watch.register(str(sample))
    watch.clear_registered_path()
    clock.now += 24 * 3600

    result = watch.register(str(real))

    assert result.state == "first"
    assert result.delta.added == REAL_ROWS[1:]
    assert result.delta.removed == []
    assert result.rows_seen == 12


def test_changing_workbook_keeps_the_previous_mapping_and_checks_it(tmp_path):
    """Ticket 02: a new workbook path must not wipe a saved mapping without
    saying so. The mapping is kept, re-checked against the new file, and
    applied when that file carries its sheet and columns."""
    sample = tmp_path / "sample.xlsx"
    real = tmp_path / "real.xlsx"
    watch, _clock = make_watch({str(sample): SAMPLE_ROWS, str(real): REAL_ROWS})
    watch.register(str(sample))
    mapping = {
        "sheet": "Sheet1",
        "columns": {"deal": "Deal", "region": "Region", "stage": "Stage",
                    "amount": "Amount", "close": "Close date"},
    }
    watch.set_mapping(mapping)

    watch.register(str(real))

    assert watch.mapping == mapping
    assert watch.status()["mapping"] == mapping
    assert watch.status()["mapping_state"] is None


def test_stage_summary_uses_real_stages_and_skips_blank_cells(tmp_path):
    book = tmp_path / "real.xlsx"
    watch, _clock = make_watch({str(book): REAL_ROWS + [["No stage", "APAC", "", 99.0, "2027-01-20"]]})
    watch.register(str(book))

    assert watch.status()["stages"] == [
        {"stage": "Proposal", "deals": 6},
        {"stage": "Discovery", "deals": 6},
    ]


def test_assistant_context_names_a_new_baseline_not_a_24_hour_change():
    status = {
        "configured": True,
        "path": "real.xlsx",
        "state": "first",
        "delta": {"added": REAL_ROWS[1:], "removed": [], "unchanged": 0},
        "examples": [],
    }

    context = build_context(status, None)

    assert "New workbook baseline" in context
    assert "12 rows added" in context
    assert "0 rows removed" in context
    assert "Changed in the last 24 hours" not in context
    assert "Sample company" not in context


def test_tracker_heuristic_does_not_choose_probability():
    choice = heuristic(
        ["Region", "Probability", "Amount"],
        [["AMER", index / 10, 10 + index / 100] for index in range(12)]
        + [["EMEA", index / 10, 10 + index / 100] for index in range(12)]
        + [["APAC", index / 10, 10 + index / 100] for index in range(12)],
    )

    assert choice["valueColumn"] == "Amount"


def test_workbook_insight_reads_the_chosen_dimension_only():
    rows = []
    for region, probability, amount in (
        ("AMER", 0.95, 10), ("AMER", 0.90, 11), ("AMER", 0.85, 12),
        ("EMEA", 0.10, 20), ("EMEA", 0.15, 21), ("EMEA", 0.20, 22),
        ("APAC", 0.05, 30), ("APAC", 0.08, 31), ("APAC", 0.12, 32),
    ):
        rows.append([region, probability, amount])
    payload = {
        "tracker": {
            "valueColumn": "Amount",
            "labelColumn": "Region",
            "table": {"headers": ["Region", "Probability", "Amount"], "rows": rows},
        }
    }
    context = InsightContext(preferences=defaults(), now=1_700_000_000.0)

    reading = workbook.derive({"id": "excel-report", "payload": payload}, payload, context)

    assert reading.elements
    assert all("Probability" not in entry.get("columns", ()) for entry in reading.why)
    assert "Probability" not in reading.press["text"]


def test_explain_prompt_requires_interpretation_not_repetition():
    prompts = []

    def complete(prompt):
        prompts.append(prompt)
        return "The concentration makes the total fragile. Check the AMER rows first."

    press.draft_reply(
        None,
        {"kind": "explain-range", "text": "AMER is 64% of Probability: 375 of 585."},
        preferences=defaults(),
        complete=complete,
    )

    assert "Do not repeat" in prompts[0]
    assert "what to check next" in prompts[0]


def test_explain_uses_local_interpretation_when_the_model_repeats():
    finding = "AMER is 64% of Probability: 375 of 585."
    guidance = "The total depends heavily on one group, so check that group's rows first."

    answer = press.draft_reply(
        None,
        {"kind": "explain-range", "text": finding, "guidance": guidance},
        preferences=defaults(),
        complete=lambda _prompt: finding,
    )

    assert answer["status"] == "draft"
    assert answer["source"] == "local"
    assert answer["text"] == guidance
    assert answer["text"] != finding
