"""Home's decks rows: a running deck shows without a file, a degraded one does not."""

from nexuusbot.server.dashboard_state import deck_rows


def _run(run_id, status, artifact, brief="the Q3 review"):
    return {"id": run_id, "agentId": "presentation", "brief": brief, "status": status,
            "artifact": artifact, "createdTs": 1_766_000_000 + run_id}


def test_a_running_presentation_is_listed_with_the_brief_and_no_file():
    rows = deck_rows([_run(4, "running", {"kind": "presentation", "phase": "planning",
                                          "templateId": "starter", "variant": "dark"})])
    assert rows == [{"id": 4, "title": "the Q3 review", "template": "starter",
                     "variant": "dark", "status": "running", "file": "",
                     "createdAt": 1_766_000_004}]


def test_a_degraded_presentation_without_a_file_stays_out():
    assert deck_rows([_run(5, "degraded", None)]) == []
    assert deck_rows([_run(6, "degraded", {"kind": "presentation", "phase": "fill-failed"})]) == []


def test_a_finished_deck_keeps_its_file_and_other_agents_are_not_decks():
    finished = {"kind": "presentation", "title": "The Q3 Review", "templateId": "starter",
                "variant": "dark", "file": "abc/deck.pptx"}
    rows = deck_rows([_run(7, "ok", finished),
                      {"id": 8, "agentId": "worksheet-brief", "brief": "x", "status": "running",
                       "artifact": None, "createdTs": 1}])
    assert [row["id"] for row in rows] == [7]
    assert rows[0]["file"] == "abc/deck.pptx"
    assert rows[0]["title"] == "The Q3 Review"
