"""Every setting of ``tab_options()`` reaches the finished table, one by one."""

import inspect
import re
import warnings

import pandas as pd
import pytest
from great_tables import GT, loc, style

from tabular_report._great_tables import from_great_tables, lay_out
from tabular_report._settings import Settings

DATA = pd.DataFrame(
    {
        "g": ["aa", "aa", "bb"],
        "p": ["x", "y", "z"],
        "a": [1.5, None, 3.0],
        "b": [10, 20, 30],
    }
)
NAMES = [
    name
    for name in inspect.signature(GT.tab_options).parameters
    if name != "self" and not name.startswith("ihtml")
]
NO_EFFECT = {
    # Only for a web page.
    *("container_width", "container_height", "container_padding_x"),
    *("container_padding_y", "container_overflow_x", "container_overflow_y"),
    *("table_layout", "quarto_disable_processing"),
    # great_tables overrides them, so a browser does not show them either.
    *("heading_title_font_weight", "heading_subtitle_font_weight"),
}
VALUES = {
    "table_layout": "auto",
    "row_striping_include_table_body": False,
    "container_overflow_x": "hidden",
    "container_overflow_y": "hidden",
    "table_additional_css": [".gt_row {color: #123456;}"],
    "table_font_names": ["Courier New"],
    "footnotes_marks": "letters",
    "footnotes_spec_ref": "^b",
    "footnotes_spec_ftr": "^b",
    "footnotes_order": "marks_first",
    "source_notes_sep": " @@ ",
}


def made(beside, **options):
    table = (
        GT(DATA, rowname_col="p", groupname_col="g", id="t")
        .tab_header("T", "S")
        .tab_spanner("SP", ["a", "b"])
        .tab_stubhead("H")
        .tab_stub_indent(rows=[0], indent=3)
        .tab_footnote("One", loc.body("a", [0]))
        .tab_footnote("Two", loc.body("b", [1]))
        .tab_footnote("No mark")
        .tab_source_note("SN")
        .tab_source_note("SN2")
        .opt_row_striping()
        .tab_style(style.text(weight="bold"), loc.body("a", [0]))
        .grand_summary_rows(fns={"Tot": lambda x: x[["b"]].sum()})
        .summary_rows(fns={"Sub": lambda x: x[["b"]].sum()})
        .tab_options(row_group_as_column=beside)
        .tab_options(**options)
    )
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        source = from_great_tables(table)
        return lay_out(source, Settings(columns=(), page=source.page))


def other(name, now):
    """A value that differs from the one it has."""
    if name in VALUES:
        return VALUES[name]
    if "color" in name:
        return "#123456"
    if name.endswith("style"):
        return "dashed" if "border" in name or "line" in name else "italic"
    if name.endswith("weight"):
        return "bold"
    if name.endswith("transform"):
        return "uppercase"
    if name.endswith("align"):
        return "right" if now == "left" else "left"
    if isinstance(now, bool):
        return not now
    return "17px"


def changes(name):
    now = getattr(getattr(GT(DATA)._options, name), "value", None)
    # The line must be there, and win, to be seen with another style or colour.
    line = re.fullmatch(r"(.*(?:border|lines).*)_(style|width|color)", name)
    around = {}
    if line:
        strong = {"style": "solid", "width": "9px", "color": "#00FF00"}
        around = {f"{line[1]}_{end}": value for end, value in strong.items()}
        around = {key: value for key, value in around.items() if key in NAMES}
    if name == "source_notes_sep":
        around = {"source_notes_multiline": False}
    if name == "table_font_color_light":
        around = {"table_background_color": "#000000"}
    new = {**around, name: other(name, now)}
    return any(made(side, **around) != made(side, **new) for side in (False, True))


@pytest.mark.parametrize("name", NAMES)
def test_a_setting_reaches_the_finished_table(name):
    assert changes(name) == (name not in NO_EFFECT)
