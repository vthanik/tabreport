"""Small example tables, made from the public CDISC pilot study."""

from __future__ import annotations

import csv
import io
from importlib.resources import files
from importlib.util import find_spec
from typing import Any

import narwhals as nw

from ._errors import InputError

__all__ = ["adverse_events", "demographics"]


def _read(name: str, whole: tuple[str, ...] = ()) -> Any:
    raw = files("tabular_report").joinpath(f"_data/{name}.csv").read_text("utf-8")
    rows = list(csv.DictReader(io.StringIO(raw)))
    columns: dict[str, list[Any]] = {
        key: [int(r[key]) if key in whole else r[key] for r in rows] for key in rows[0]
    }
    for library in ("pandas", "polars", "pyarrow"):
        if find_spec(library):
            return nw.from_dict(columns, backend=library).to_native()
    raise InputError("The example tables need pandas or Polars. Install one of them.")


def demographics() -> Any:
    """Age, sex and race by treatment arm. One row for each row of the table."""
    return _read("demographics")


def adverse_events() -> Any:
    """Adverse events by system organ class and preferred term."""
    return _read("adverse_events", ("indent_level", "n_total", "soc_n"))
