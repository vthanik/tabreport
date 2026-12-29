"""The 36 examples of the website, which are also in the articles of the R package.

Each file in docs/examples/ runs by itself. tools/make_examples.R stores R's files
for the same tables in tests/examples/. There is none for the timetable, which is made
with great_tables, for tables that R splits over pages in another way, for the listings
that the R package has no article for, and for the two with figures:
tests/test_figure.py compares those. R has no page with several parts.
"""

from pathlib import Path

HERE = Path(__file__).parent / "examples"
FILES = sorted((HERE.parents[1] / "docs/examples").glob("*.py"))
ONLY_HERE = {
    "timetable", "listing-pages", "column-pages", "figure", "several-outputs",
    "figure-with-table",
    "listing-disposition", "listing-concentrations", "listing-adverse-events",
    "listing-laboratory", "listing-ecg",
}  # fmt: skip
FILES = [path for path in FILES if path.stem not in ONLY_HERE]


def _report(path):
    """The report that a file makes, without saving it."""
    code, save, _ = path.read_text("utf-8").partition("\nreport.save(")
    assert save, f"{path.name} saves no report"
    said = {"__name__": path.stem}
    exec(compile(code, str(path), "exec"), said)
    return said["report"]


EXAMPLES = {path.stem: lambda path=path: _report(path) for path in FILES}
