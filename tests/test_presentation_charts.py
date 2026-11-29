"""The bars role writes a native chart part, not a drawing of a chart (#445).

Spec 031 drew every exhibit from shapes, so a bars slide was rectangles and
text. This pins the follow-up: the bars role parks a real `c:chart` part
with the outline's categories, series and cached values, the package reads
that data back, a missing number still says "data needed", and the shape
drawing stays as the writer's fallback under its own switch.
"""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "src"), str(ROOT / "tests")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from nexuusbot.presentations.ooxml import (
    EXECUTIVE_PALETTE,
    MINIMAL_PALETTE,
    WORKING_PALETTE,
    build_executive_shell,
    build_minimal_shell,
    build_working_shell,
    executive_recipe,
    minimal_recipe,
    working_recipe,
)
from nexuusbot.presentations.writer import (
    chart_data,
    package_problems,
    read_parts,
    slide_texts,
    write_deck,
)

CHART_REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/chart"
CHART_TYPE = "application/vnd.openxmlformats-officedocument.drawingml.chart+xml"


def _outline(values=None):
    """A three-slide deck whose bars slide is the exhibit under test."""
    return {
        "title": "The quarter",
        "slides": [
            {"role": "title", "title": "The quarter"},
            {"role": "bars", "title": "Revenue climbed eight months straight",
             "bars": {"label": "Revenue by month",
                      "values": values or [{"label": f"M{index}", "value": index}
                                           for index in range(1, 9)]},
             "notes": "Sources: memory 1."},
            {"role": "closing"},
        ],
    }


def _written(values=None, charts=True):
    return write_deck(build_executive_shell(variant="dark"),
                      executive_recipe("dark"), _outline(values), charts=charts)


def test_a_written_bars_slide_parks_a_real_chart_part():
    """The bars role writes a c:chart part the package points a slide at."""
    blob = _written()
    assert package_problems(blob) == []
    parts = read_parts(blob)
    chart = parts["ppt/charts/chart1.xml"].decode("utf-8")
    slide = parts["ppt/slides/slide2.xml"].decode("utf-8")
    rels = parts["ppt/slides/_rels/slide2.xml.rels"].decode("utf-8")
    types = parts["[Content_Types].xml"].decode("utf-8")

    assert "<p:graphicFrame>" in slide
    assert "<c:chart " in slide and 'r:id="rId2"' in slide
    assert CHART_REL in rels and 'Target="../charts/chart1.xml"' in rels
    assert f'PartName="/ppt/charts/chart1.xml" ContentType="{CHART_TYPE}"' in types

    assert "<c:barChart>" in chart
    assert "<c:barDir val=\"col\"/>" in chart
    assert chart.count("<c:ser>") == 1
    assert "<c:cat>" in chart and "<c:val>" in chart
    assert "<c:numCache>" in chart
    # The eight values of the outline are the eight cached points.
    cache = re.search(r"<c:numCache>.*?</c:numCache>", chart, re.S).group(0)
    values = [float(value) for value in re.findall(r"<c:v>([^<]+)</c:v>", cache)]
    assert values == [float(index) for index in range(1, 9)]
    # No rectangle drawing survives beside the chart.
    assert 'name="Bar 1"' not in slide
    assert 'name="Baseline"' not in slide


def test_the_chart_reads_back_categories_series_and_values():
    """The reader validates the package and reads the chart's own cache."""
    blob = _written()
    data = chart_data(blob)
    assert [row["slide"] for row in data] == [2]
    assert data[0]["categories"] == [f"M{index}" for index in range(1, 9)]
    assert data[0]["series"] == [
        {"name": "Revenue by month", "values": [float(index) for index in range(1, 9)]},
    ]
    # The deck's reading order is unchanged: each number then its label.
    assert slide_texts(blob)[1]["texts"] == [
        "Revenue climbed eight months straight",
        *[text for index in range(1, 9) for text in (str(index), f"M{index}")],
    ]


def test_the_shape_drawing_is_the_writer_fallback():
    """charts=False keeps the 031 drawing, so a chartless package still reads."""
    blob = _written(charts=False)
    assert package_problems(blob) == []
    parts = read_parts(blob)
    assert not any(name.startswith("ppt/charts/") for name in parts)
    assert chart_data(blob) == []
    slide = parts["ppt/slides/slide2.xml"].decode("utf-8")
    assert 'name="Baseline"' in slide
    assert 'name="Bar 1"' in slide and 'name="Bar 8"' in slide
    assert "<p:graphicFrame>" not in slide
    assert slide_texts(blob)[1]["texts"] == [
        "Revenue climbed eight months straight",
        *[text for index in range(1, 9) for text in (str(index), f"M{index}")],
    ]


def test_a_missing_value_reads_data_needed_in_the_chart_data():
    """A value the guard replaced stays visible inside the chart's data."""
    values = [{"label": "Earlier", "value": 1},
              {"label": "Current", "value": "[data needed]"},
              {"label": "Next", "value": 1}]
    blob = _written(values)
    assert package_problems(blob) == []
    chart = read_parts(blob)["ppt/charts/chart1.xml"].decode("utf-8")
    assert "data needed" in chart
    data = chart_data(blob)
    assert data[0]["categories"] == ["Earlier", "Current [data needed]", "Next"]
    assert data[0]["series"][0]["values"] == [1.0, "[data needed]", 1.0]
    assert "[data needed]" in " ".join(slide_texts(blob)[1]["texts"])


def test_every_template_that_carries_bars_uses_its_own_palette():
    """Executive, Minimal and Working each park a chart in their accent."""
    cases = [
        (build_executive_shell, executive_recipe, EXECUTIVE_PALETTE),
        (build_minimal_shell, minimal_recipe, MINIMAL_PALETTE),
        (build_working_shell, working_recipe, WORKING_PALETTE),
    ]
    for build_shell, recipe_for, palette in cases:
        blob = write_deck(build_shell(variant="dark"), recipe_for("dark"), _outline())
        assert package_problems(blob) == []
        chart = read_parts(blob)["ppt/charts/chart1.xml"].decode("utf-8")
        assert f'<a:srgbClr val="{palette["dark"]["accent"]}"/>' in chart
        assert "<c:barChart>" in chart
        # The chart part carries explicit colours, and they are all palette roles.
        colours = set(re.findall(r'<a:srgbClr val="([0-9A-F]{6})"/>', chart))
        assert colours <= set(palette["dark"].values()), colours
