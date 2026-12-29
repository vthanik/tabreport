"""The tables that tools/make_reference.R makes too."""

import narwhals as nw
import pandas as pd

import tabular_report as tr

ARMS = {
    "placebo": "Placebo",
    "drug_50": "Drug 50",
    "drug_100": "Drug 100",
    "Total": "Total",
}
SALES = {
    "product": ["Keyboard", "Mouse", "Monitor", "Total"],
    "units": [120, 310, 45, 475],
    "revenue": [5988.00, 6045.00, 10305.00, 22338.00],
}
STYLED = {
    "item": ["first", "second", "\u03b1 \u2265 65", "a & b <c>", ""],
    "left": ["  two spaces", "line one\nline two", "{curly} \\ slash", "", "x"],
    "mid": ["one", "two", "three", "four", "five"],
    "right": ["r1", "r2", "r3", "\U0001f600", "r5"],
    "low": [-1.5, 2.0, -30.25, None, 0.0],
    "high": [100000, 0.5, 1234567, 12, 3],
}


def _strict(frame, data):
    """Polars wants one kind of number in a column."""
    return frame({k: _floats(v) for k, v in data.items()})


def _floats(values):
    mixed = any(isinstance(v, float) for v in values)
    return [float(v) if mixed and v is not None else v for v in values]


def sales(frame=pd.DataFrame):
    labels = {"product": "Product", "units": "Units", "revenue": "Revenue"}
    return (
        tr.Report(_strict(frame, SALES), columns=labels)
        .title("Sales by product")
        .style(columns="revenue", format=",.2f")
        .style(rows={"product": "Total"}, bold=True)
    )


def demo():
    return (
        tr.Report(tr.data.demographics(), columns={"stat_label": "Statistic", **ARMS})
        .title("Table 14.1.1", "Demographics", "Safety Population")
        .show_n({"placebo": 86, "drug_50": 96, "drug_100": 72, "Total": 254})
        .groups("variable")
        .footnote("Percentages are based on the number of subjects in each arm.")
    )


def styled(frame=pd.DataFrame):
    labels = {
        "item": "Item",
        "left": "Left",
        "mid": "Middle",
        "right": "Right",
        "low": "low",
        "high": "high",
    }
    return (
        tr.Report(_strict(frame, STYLED), columns=labels)
        .title("Colours, signs & <brackets>")
        .footnote("First note: \u2265 65 {{years}}.", "Second note \\ backslash.")
        .style(columns="mid", align="center")
        .style(columns="right", align="right")
        .style(columns="left", color="navy", italic=True)
        .style(cells=nw.col("low") < 0, color="red", bold=True)
        .style(rows={"item": "second"}, background="#D3D3D3")
        .style(columns="right", underline=True)
        .page(font="Arial", font_size=9, orientation="portrait", size="a4")
    )


MARKED = [
    "**b** and *i*",
    "***both*** `code`",
    "x^2^ H~2~O",
    "one<br>two",
    "[a & b](https://example.org/?a=1&b=2)",
    "~~old~~ <u>new</u>",
]


def marked(frame=pd.DataFrame):
    md = tr.markdown
    data = frame({"text": MARKED, "plain": MARKED})
    return (
        tr.Report(data, columns={"text": md("*Text*^1^"), "plain": "Plain"})
        .title(md("Table *1* [link](https://example.org)"))
        .footnote(md("Note^a^ with **bold** and [mail](mailto:a@example.org)"))
        .style(columns="text", format=md)
    )


SAFETY = {"placebo": 86, "drug_50": 96, "drug_100": 72, "Total": 254}


def ae():
    return (
        tr.Report(
            tr.data.adverse_events(),
            columns={"term": "SOC / Preferred Term", **ARMS},
        )
        .title(
            "Table 14.3.2",
            "Adverse Events by SOC and Preferred Term",
            "Safety Population",
        )
        .show_n(SAFETY)
        .style(columns="term", indent_by="indent_level")
        .style(rows={"row_type": "soc"}, bold=True)
        .page(keep_together="soc", keep_rows=(3, 2), continuation="(continued)")
        .footnote("A subject is counted once in each row.")
    )


def spans():
    labels = {
        "stat_label": "Statistic",
        "placebo": "Placebo",
        "drug_50": "50 mg",
        "drug_100": "100 mg",
        "Total": "Total",
    }
    return (
        tr.Report(tr.data.demographics(), columns=labels)
        .title("Table 14.1.1", "Demographics", "Safety Population")
        .show_n(SAFETY)
        .spanners({"Treatment": ["placebo", {"Active drug": ["drug_50", "drug_100"]}]})
        .groups("variable")
    )


def wide():
    return (
        tr.Report(tr.data.demographics(), columns={"stat_label": "Statistic", **ARMS})
        .title("Table 14.1.1", "Demographics", "Safety Population")
        .style(columns=list(ARMS), align="decimal")
        .groups("variable")
        .page(panels=2, continuation="(continued)")
        .footnote("Percentages are based on the number of subjects in each arm.")
    )


SEXES = {
    "F": {"placebo": 53, "drug_50": 55, "drug_100": 35, "Total": 143},
    "M": {"placebo": 33, "drug_50": 41, "drug_100": 37, "Total": 111},
}


def pressure():
    data = tr.data.blood_pressure_by_sex()
    keep = (data["paramcd"] == "SYSBP") & data["visit"].isin(["Baseline", "Week 8"])
    return data[keep].reset_index(drop=True)


def by_sex():
    return (
        tr.Report(pressure(), columns={"stat_label": "Statistic", **ARMS})
        .title("Table 14.3.7", "Systolic Blood Pressure by Sex", "Safety Population")
        .split_by("sex", label="Sex: {sex}", show_n=SEXES)
        .groups("visit")
        .footnote("SD: standard deviation.")
    )


TABLES = {
    "sales": sales,
    "demo": demo,
    "styled": styled,
    "marked": marked,
    "ae": ae,
    "spans": spans,
    "wide": wide,
    "by_sex": by_sex,
}
