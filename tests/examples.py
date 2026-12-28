"""The 36 examples of the website, which are also in the articles of the R package.

Each file in docs/examples/ runs by itself. tools/make_examples.R stores R's files
for the same tables in tests/examples/. The timetable is made with great_tables, so
there is no R file for it.
"""

from pathlib import Path

HERE = Path(__file__).parent / "examples"
FILES = sorted((HERE.parents[1] / "docs/examples").glob("*.py"))
FILES = [path for path in FILES if path.stem != "timetable"]


def _report(path):
    """The report that a file makes, without saving it."""
    code, save, _ = path.read_text("utf-8").partition("\nreport.save(")
    assert save, f"{path.name} saves no report"
    said = {"__name__": path.stem}
    exec(compile(code, str(path), "exec"), said)
    return said["report"]


EXAMPLES = {path.stem: lambda path=path: _report(path) for path in FILES}
