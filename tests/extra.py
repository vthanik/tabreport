"""Tables for looks that no example article shows, as tools/make_extra.R makes them."""

import json
from pathlib import Path

import pandas as pd

import tabular_report as tr

HERE = Path(__file__).parent / "extra"
ARMS = {
    "placebo": "Placebo",
    "drug_50": "Drug 50",
    "drug_100": "Drug 100",
    "Total": "Total",
}
ACTIVE = {"Active": ["drug_50", "drug_100"]}


def data():
    return pd.DataFrame(json.loads((HERE / "demo.json").read_text("utf-8")))


def base(first=None):
    names = {**(first or {}), "stat_label": "Statistic", **ARMS}
    return (
        tr.Report(data(), columns=names)
        .title("Table 1", "Demographics")
        .footnote("Note one.", "Note two.")
        .style(columns=list(ARMS), align="decimal")
    )


def grid():
    # The grid of the R package also has a line above the notes.
    report = base().spanners(ACTIVE).groups("variable").page(lines="grid")
    return report.page(lines={"footnote": "0.5pt solid"})


def stripe():
    return base().groups("variable").page(stripe="#EEEEEE")


def parts():
    return (
        base()
        .spanners(ACTIVE)
        .groups("variable")
        .page(
            page_header={"left": "L", "right": "Page {page}"},
            page_footer={"center": "C"},
        )
        .style(
            part="title",
            background="#DDDDDD",
            color="navy",
            italic=True,
            border_bottom="1pt solid red",
        )
        .style(
            part="footnote",
            background="#DDDDDD",
            color="navy",
            italic=True,
            font_size=8,
        )
        .style(part="group", color="navy", background="#EEEEEE", bold=False)
        .style(part="header", italic=True, font_size=9)
        .style(
            part="page_header",
            background="#DDDDDD",
            color="gray",
            border_bottom="0.5pt solid",
        )
        .style(part="page_footer", bold=True, border_top="0.5pt solid")
        .style(part="table", border="1pt solid navy")
    )


def foot():
    return base({"variable": "variable"}).page(
        lines={"footnote": "0.5pt solid", "bottom": None},
        spacing={"title": (0, 2), "footnote": (1, 0)},
    )


def marks():
    median = {"stat_label": "Median"}
    return (
        base()
        .groups("variable")
        .footnote("On a group.", rows={"variable": "Sex, n (%)"}, part="group")
        .footnote("On a title.", part="title")
        .footnote("On a cell.", rows=median, columns="placebo")
        .footnote("Twice.", rows=median, columns="placebo")
        .page(footnote_marks="numbers")
    )


def section():
    table = data()
    table["s"] = (["A", "B"] * len(table))[: len(table)]
    return (
        tr.Report(table, columns={"variable": "Variable", **label_names()})
        .title("T")
        .split_by("s", label="S: {s}")
        .style(
            part="section",
            background="#DDDDDD",
            color="navy",
            italic=True,
            border_bottom="1pt solid",
        )
    )


def padding():
    return (
        base()
        .spanners(ACTIVE)
        .groups("variable")
        .style(padding=8)
        .style(rows={"stat_label": "Median"}, columns="placebo", padding={"left": 20})
        .style(part="header", padding={"top": 6, "bottom": 1})
        .style(part="header", columns="Total", padding={"right": 30})
        .style(part="group", padding={"top": 5})
    )


def narrow():
    return base().groups("variable").style(padding={"left": 2, "right": 1})


def label_names():
    return {name: name for name in ("stat_label", *ARMS)}


EXTRA = {
    f.__name__: f for f in (grid, stripe, parts, foot, marks, section, padding, narrow)
}
