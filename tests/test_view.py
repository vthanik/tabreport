"""A long table on the screen: page by page, and never with rows that are lost."""

import importlib.util
import json
import re
import shutil
import subprocess
import sys
import time

import pandas as pd
import pytest
from great_tables import GT
from readers import docx_rows

import tabreport as tr
from tabreport._html import read

MORE = " (continued)"


def listing(rows=254, n=None, **words):
    data = pd.DataFrame(
        {
            "subject": [f"S{i}" for i in range(1, rows + 1)],
            "arm": [f"Arm {i // 60}" for i in range(rows)],
            "value": range(rows),
        }
    )
    report = tr.Report(
        data, row_labels="subject", **words, columns=["value"]
    ).row_labels(header="Subject")
    report = report.column_headers({"value": "Value"}, n=n or {"Value": rows})
    return report.title("Listing 1").add_footnote("End.")


class Screen:
    """What a browser shows, by the few rules of CSS that the view uses.

    ``styles=False`` is a notebook that takes the style sheet away.
    """

    def __init__(self, html, styles=True):
        self.html = html
        self.root = read(html)
        nodes = list(self.root.walk())
        sheets = [node.text() for node in nodes if node.tag == "style"]
        self.sheet = sheets[0] if sheets and styles else ""
        self.inputs = [node for node in nodes if node.tag == "input"]
        self.pages = [node for node in self.inputs if node.get("type") == "radio"]

    def hidden(self, node, page, whole):
        name = self.pages[page - 1].get("id") if self.pages else ""
        paged = bool(self.sheet) and not whole
        if node.tag == "tbody":
            rule = f"#{name}:checked~.tabreport tbody:not(.{name})"
            assert not paged or f"{rule}:not(.trp-on){{display:none}}" in self.sheet
            return paged and not {name, "trp-on"} & node.classes
        if node.tag == "div" and "tabreport" in node.classes and self.pages:
            many = self.html.count('class="tabreport ') > 1
            rule = f"#{name}:checked~.tabreport:not(.{name}){{display:none}}"
            assert not (many and paged) or rule in self.sheet
            return paged and many and name not in node.classes
        if "trp-again" in node.classes:
            assert "display:none" in node.get("style")
            return not paged
        if "trp-gap" in node.classes:
            return paged
        if "trp-bar" in node.classes:
            assert "display:none" in node.get("style")
            shown = self.pages[0].get("name") + "-all" if whole else name
            return not self.sheet or shown not in node.classes
        return False

    def text(self, page=1, whole=False):
        """The first cell of each row, the header and the notes too."""
        out = []

        def walk(node):
            if self.hidden(node, page, whole):
                return
            if node.tag == "tr":
                out.append(node.elements("td", "th")[0].text())
            for child in node.elements():
                walk(child)

        walk(self.root)
        return out

    def bar(self, page=1, whole=False):
        bars = [node for node in self.root.walk() if "trp-bar" in node.classes]
        (one,) = [node for node in bars if not self.hidden(node, page, whole)]
        shown = (n for n in one.elements() if "trp-out" not in n.classes)
        return [n.get("data-said") for n in shown]


def subjects(lines):
    return [int(line[1:]) for line in lines if re.fullmatch(r"S\d+", line)]


def test_up_to_100_rows_nothing_changes():
    html = listing(100)._repr_html_()
    assert "<input" not in html and "<style" not in html and html.count("<tbody") == 1


def test_more_than_100_rows_are_shown_50_at_a_time():
    screen = Screen(listing()._repr_html_())
    assert len(screen.pages) == 6
    assert subjects(screen.text(1)) == list(range(1, 51))
    assert subjects(screen.text(6)) == list(range(251, 255))
    # The column headers and the note are on every page, the title too.
    for page in (1, 3):
        assert screen.text(page)[0] == "Subject" and screen.text(page)[-1] == "End."
    # Once to see, and once as the name of the table for readers who hear it.
    assert screen.html.count(">Listing 1<") == 1
    assert screen.html.count("Listing 1") == 2
    assert "checked" in screen.pages[0].attributes
    assert sum("checked" in one.attributes for one in screen.inputs) == 1


def test_the_bar_below_the_table():
    screen = Screen(listing(1000)._repr_html_())
    last = ["Next", "Last", "Rows 1 to 50 of 1000", "Show all"]
    assert screen.bar(1) == ["1", "2", "3", "4", "5", "...", "20", *last]
    middle = ["First", "Previous", "1", "...", "9", "10", "11", "...", "20"]
    assert screen.bar(10)[:9] == middle
    assert screen.bar(17)[2:9] == ["1", "...", "16", "17", "18", "19", "20"]
    assert screen.bar(16)[2:9] == ["1", "...", "15", "16", "17", "...", "20"]
    assert screen.bar(20)[:4] == ["First", "Previous", "1", "..."]
    assert screen.bar(20)[-2:] == ["Rows 951 to 1000 of 1000", "Show all"]
    assert screen.bar(whole=True) == ["Rows 1 to 1000 of 1000", "Show pages"]
    few = Screen(listing(120)._repr_html_())
    assert few.bar(3) == [
        *("First", "Previous", "1", "2", "3", "Rows 101 to 120 of 120", "Show all")
    ]


def test_the_buttons_belong_to_their_own_table():
    report = listing(300)
    first, second = Screen(report._repr_html_()), Screen(report._repr_html_())
    names = [{one.get("id") for one in s.inputs} for s in (first, second)]
    assert not names[0] & names[1]
    assert first.pages[0].get("name") != second.pages[0].get("name")
    for screen, own in zip((first, second), names, strict=True):
        assert len(own) == len(screen.inputs) == 7
        labels = {n.get("for") for n in screen.root.walk() if n.tag == "label"}
        assert labels == own
    # A screen reader says what each one is for.
    assert first.pages[2].get("aria-label") == "Page 3, rows 101 to 150"


@pytest.mark.parametrize("rows", [101, 254, 5000])
def test_every_row_is_there_once_and_all_can_be_shown(rows):
    html = listing(rows)._repr_html_()
    screen = Screen(html)
    want = list(range(1, rows + 1))
    if rows < 1000:
        pages = range(1, len(screen.pages) + 1)
        assert [s for page in pages for s in subjects(screen.text(page))] == want
    assert subjects(screen.text(whole=True)) == want
    # A notebook that takes the styles or the buttons away shows them all.
    bare = Screen(html, styles=False)
    assert subjects(bare.text()) == want
    assert all("display:none" in one.get("style") for one in bare.inputs)
    # Then there is no text of the buttons either.
    assert "Show all<" not in html and ">Next" not in html and "content:attr(" in html
    # marimo never shows again what has this attribute.
    assert not any("hidden" in node.attributes for node in screen.root.walk())
    # Without a chosen button, no rule hides a row. Nor does one on paper.
    assert screen.sheet.startswith("@media screen{")
    hides = re.findall(r"([^{}]*)\{display:none\}", screen.sheet)
    assert hides and all(":checked~" in rule for rule in hides)


def test_a_large_table_is_quick():
    start = time.perf_counter()
    whole = "".join(listing(100)._repr_html_() for _ in range(50))
    between = time.perf_counter()
    paged = listing(5000)._repr_html_()
    assert time.perf_counter() - between < 2 * (between - start) + 1
    assert len(paged) < 1.35 * len(whole)


def test_a_file_has_no_buttons(made):
    assert b"<input" not in made(listing(300), "html")


def test_a_group_that_goes_on():
    report = listing(240, row_groups="arm")
    screen = Screen(report._repr_html_())
    page = screen.text(2)
    assert page[1:3] == ["Arm 0" + MORE, "S51"]
    # Arm 1 starts at row 61, below an empty line.
    at = page.index("Arm 1")
    assert not page[at - 1].strip() and page[at + 1] == "S61"
    whole = screen.text(whole=True)
    assert MORE not in str(whole) and whole.count("Arm 0") == 1
    assert MORE not in str(Screen(screen.html, styles=False).text())
    bare = Screen(report.replace_text({"(continued)": ""})._repr_html_())
    assert bare.text(2)[1:3] == ["Arm 0", "S51"]


def test_a_page_that_starts_with_a_group():
    data = pd.DataFrame({"g": [i // 50 for i in range(150)], "x": range(150)})
    data["g"] = "G" + data["g"].astype(str)
    data["x"] = "S" + (data["x"] + 1).astype(str)
    screen = Screen(tr.Report(data, row_groups="g")._repr_html_())
    # No empty line at the top, and no label alone at the bottom.
    assert screen.text(2)[:3] == ["x", "G1", "S51"]
    assert screen.text(1)[-1] == "S50"
    whole = screen.text(whole=True)
    assert not whole[whole.index("G1") - 1].strip()


def test_the_groups_of_a_great_tables_table():
    data = pd.DataFrame(
        {
            "g": [f"G{i // 60}" for i in range(130)],
            "x": [f"S{i + 1}" for i in range(130)],
        }
    )
    table = GT(data, groupname_col="g").tab_header("Title").tab_source_note("Source.")
    screen = Screen(tr.Report(table).add_footnote("End.")._repr_html_())
    assert len(screen.pages) == 3
    second = screen.text(2)
    assert second[:4] == ["Title", "x", "G0" + MORE, "S51"]
    assert second[-2:] == ["Source.", "End."]
    assert subjects(second) == list(range(51, 101))
    assert screen.bar(3)[-2] == "Rows 101 to 130 of 130"


def test_a_cell_over_several_rows_is_not_cut():
    data = pd.DataFrame(
        {
            "g": [f"G{i // 7}" for i in range(140)],
            "x": [f"S{i + 1}" for i in range(140)],
        }
    )
    table = GT(data, groupname_col="g").tab_options(row_group_as_column=True)
    root = read(tr.Report(table)._repr_html_())
    bodies = [node for node in root.walk() if node.tag == "tbody"]
    assert len(bodies) == 3
    for body in bodies:
        rows = body.elements("tr")
        for i, row in enumerate(rows):
            for cell in row.elements("td"):
                assert i + int(cell.get("rowspan") or 1) <= len(rows)
    assert len(bodies[0].elements("tr")) == 49


def test_each_value_of_a_page_column_starts_a_page():
    report = listing(130, {("all", "Value"): 130}, pages="arm")
    screen = Screen(report._repr_html_())
    assert [len(subjects(screen.text(p))) for p in (1, 2, 3, 4, 5)] == [50, 10] * 2 + [
        10
    ]
    assert "Rows 51 to 60 of 130" in screen.bar(2)
    assert "Arm 1" in screen.html
    assert subjects(screen.text(whole=True)) == list(range(1, 131))


def test_a_page_ends_with_the_last_line_of_the_table():
    html = listing(150).borders("below table", linewidth=2, color="navy")._repr_html_()
    sheet = Screen(html).sheet
    assert "tbody.trp-cut{border-bottom:2pt solid #000080!important}" in sheet
    assert html.count(" trp-cut") == 2


# ---- Quarto -----------------------------------------------------------------


def say(monkeypatch, tmp_path, target):
    path = tmp_path / "info.json"
    path.write_text(json.dumps({"format": {"identifier": {"base-format": target}}}))
    monkeypatch.setenv("QUARTO_EXECUTE_INFO", str(path))


@pytest.mark.parametrize("target", ["html", "revealjs", "epub", "typst", "email"])
def test_a_quarto_document_has_the_whole_table(tmp_path, monkeypatch, target):
    say(monkeypatch, tmp_path, target)
    assert "<input" not in listing(300)._repr_html_()


def test_an_older_quarto_has_it_too(monkeypatch):
    monkeypatch.setenv("QUARTO_FIG_WIDTH", "7")
    assert "<input" not in listing(300)._repr_html_()


@pytest.mark.skipif(
    not shutil.which("quarto") or not importlib.util.find_spec("ipykernel"),
    reason="needs Quarto and ipykernel",
)
def test_a_real_quarto_document(tmp_path, monkeypatch):
    code = """
        import pandas as pd
        import tabreport as tr
        data = pd.DataFrame({"s": [f"S{i}" for i in range(1, 255)]})
        tr.Report(data).title("Whole")
        """
    lines = [line.strip() for line in code.strip().splitlines()]
    chunk = "\n".join(["```{python}", *lines, "```"])
    (tmp_path / "t.qmd").write_text(f"---\ntitle: T\n---\n\n{chunk}\n")
    monkeypatch.setenv("QUARTO_PYTHON", sys.executable)
    want = list(range(1, 255))
    for kind in ("html", "docx"):
        run = ["quarto", "render", "t.qmd", "--to", kind, "--no-execute-daemon"]
        done = subprocess.run(run, cwd=tmp_path, capture_output=True, text=True)
        assert not done.returncode, done.stderr
    page = (tmp_path / "t.html").read_text("utf-8")
    assert [int(n) for n in re.findall(r">S(\d+)<", page)] == want
    assert 'type="radio"' not in page
    cells = [row[0] for row in docx_rows((tmp_path / "t.docx").read_bytes())]
    assert subjects(cells) == want
