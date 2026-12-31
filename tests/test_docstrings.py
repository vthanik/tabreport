"""The example in the help of each function runs and prints what it says."""

from __future__ import annotations

import doctest
import inspect

import pytest

import tabreport as tr

PUBLIC = {n: v for n, v in vars(tr).items() if n in tr.__all__ and callable(v)}
ALL = {
    **{n: v for n, v in PUBLIC.items() if not n.startswith("ReportE")},
    **{f"Report.{n}": v for n, v in vars(tr.Report).items() if n[0] != "_"},
}


@pytest.mark.parametrize("name", [n for n in ALL if n != "ReportWarning"])
def test_the_example_in_the_help_runs(name, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    what = getattr(ALL[name], "fget", ALL[name])
    test = doctest.DocTestParser().get_doctest(
        inspect.getdoc(what) or "", {}, name, None, 0
    )
    assert len(test.examples) > 2, "no complete example"
    said: list[str] = []
    assert doctest.DocTestRunner().run(test, out=said.append).failed == 0, "".join(said)
