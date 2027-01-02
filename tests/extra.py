"""Tables for looks that no example article shows, as tools/make_extra.R makes them."""

import json
from pathlib import Path

import pandas as pd
from tables import ARMS, as_in_r

import tabreport as tr

HERE = Path(__file__).parent / "extra"


def data():
    return pd.DataFrame(json.loads((HERE / "demo.json").read_text("utf-8")))


def grid():
    active = {"drug_50": "Drug 50", "drug_100": "Drug 100"}
    # The grid of the R package also has a line above the notes.
    return as_in_r(
        tr.Report(data(), row_labels="stat_label", row_groups="variable")
        .title("Table 1", "Demographics")
        .column_headers(
            {"placebo": "Placebo", "Active": active, "Total": ARMS["Total"]}
        )
        .row_labels(header="Statistic")
        .add_footnote("Note one.", "Note two.")
        .borders("all")
        .borders("above footnotes", linewidth=0.5)
    )


EXTRA = {"grid": grid}
