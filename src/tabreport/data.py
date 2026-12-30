"""Small example tables from the public CDISC pilot study."""

from __future__ import annotations

import csv
import io
from importlib.resources import files
from importlib.util import find_spec
from typing import TYPE_CHECKING, Any

import narwhals as nw

from ._errors import InputError

if TYPE_CHECKING:
    import pandas as pd
    import polars as pl

__all__ = [
    "adverse_events",
    "blood_pressure_by_sex",
    "demographics",
    "vital_signs",
]


def _read(name: str, whole: tuple[str, ...] = ()) -> Any:
    raw = files("tabreport").joinpath(f"_data/{name}.csv").read_text("utf-8")
    rows = list(csv.DictReader(io.StringIO(raw)))
    columns: dict[str, list[Any]] = {
        key: [int(r[key]) if key in whole else r[key] for r in rows] for key in rows[0]
    }
    for library in ("pandas", "polars", "pyarrow"):
        if find_spec(library):
            return nw.from_dict(columns, backend=library).to_native()
    raise InputError("The example tables need pandas or Polars. Install one of them.")


def demographics() -> pd.DataFrame | pl.DataFrame:
    """Return age, sex and race by treatment group.

    Each row is one row of the printed table: a statistic such as the mean age, or a
    category such as female.

    Returns:
        A data frame. ``variable`` holds the characteristic, such as age, and
        ``stat_label`` the statistic or category. ``placebo``, ``drug_50``, ``drug_100``
        and ``Total`` hold the values. It is a pandas data frame if pandas is installed,
        otherwise a Polars one.
    """
    return _read("demographics")


def adverse_events() -> pd.DataFrame | pl.DataFrame:
    """Return adverse events by system organ class and preferred term.

    Each row is a system organ class or one of its preferred terms, with the number and
    percentage of subjects in each treatment group.

    Returns:
        A data frame. ``term`` holds the text, ``soc`` the class it belongs to, and
        ``indent_level`` is 0 for a class and 1 for a term.
    """
    return _read("adverse_events", ("indent_level", "n_total", "soc_n"))


def vital_signs() -> pd.DataFrame | pl.DataFrame:
    """Return blood pressure and pulse by visit and treatment group.

    Each row is one statistic of one vital sign at one visit.

    Returns:
        A data frame. ``param`` holds the vital sign and ``visit`` the visit. Both can
        be used as grouping columns.
    """
    return _read("vital_signs")


def blood_pressure_by_sex() -> pd.DataFrame | pl.DataFrame:
    """Return blood pressure by sex, visit and treatment group.

    Each row is one statistic of one parameter at one visit, for one sex.

    Returns:
        A data frame. ``sex_n`` holds the number of subjects of each sex.
    """
    return _read("blood_pressure_by_sex", ("sex_n",))
