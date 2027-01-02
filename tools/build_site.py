"""Build the website: ``python tools/build_site.py``, then open site/_site/index.html.

Every example and every ``python`` block of a page is run, so that the site shows
what the code really does. An error in one of them stops the build.
"""

from __future__ import annotations

import ast
import colorsys
import contextlib
import hashlib
import inspect
import io
import json
import re
import runpy
import shutil
import subprocess
import sys
import tempfile
import textwrap
import tomllib
import warnings
from concurrent.futures import ProcessPoolExecutor
from html import escape
from pathlib import Path
from typing import Any
from unittest import mock

import check_names
import findable
import matplotlib
import pypdfium2
from PIL import Image, ImageChops

import tabreport as tr

matplotlib.use("Agg")  # Plots need no window.

ROOT = Path(__file__).parents[1]
DOCS, SITE = ROOT / "docs", ROOT / "site"
REPO = "https://github.com/vthanik/tabreport"
OUT = SITE / "pages"
PAGES = 3
"""How many pages are shown where a page is the point."""
LONG = 40
"""A table with more rows is shown in part, with a button for the rest."""

EXAMPLES = {
    "Clinical trial": {
        "Disposition": "enrolment disposition deviations populations",
        "Demographics and baseline": "demographics medical-history medications",
        "Exposure": "exposure",
        "Efficacy": "response time-to-event estimates",
        "Adverse events": "ae-overview ae-soc-pt ae-severity ae-grade "
        "ae-events ae-exposure-adjusted ae-subgroup deaths",
        "Laboratory": "change-from-baseline lab-shift lab-grade lab-marked",
        "Vital signs and ECG": "vital-signs ecg figure figure-with-table",
        "Pharmacokinetics": "pk-parameters",
        "Listings": "listing listing-disposition listing-concentrations "
        "listing-adverse-events listing-laboratory listing-ecg listing-pages "
        "column-pages "
        "coloured-cells",
    },
    "More": {
        "Page and layout": "spanning-headers spanning-headers-2 footnotes-symbols "
        "fonts-borders header-line page-header page-by wide-table no-data "
        "several-outputs",
        "From great_tables": "timetable",
    },
}
"""The order of a study report (ICH E3), without its numbers: each company has its
own. In each part the tables come first, then the figures."""
MENU = {
    "enrolment": "Enrolment by site",
    "disposition": "Overview",
    "ae-overview": "Overview",
    "ae-soc-pt": "By class and term",
    "ae-severity": "By severity",
    "ae-grade": "By grade group",
    "ae-events": "With event counts",
    "ae-exposure-adjusted": "Exposure-adjusted",
    "ae-subgroup": "By age group",
    "lab-shift": "Shift table",
    "lab-grade": "By worst grade",
    "lab-marked": "Marked abnormalities",
    "figure": "Blood pressure",
    "figure-with-table": "Figure with a table",
    "pk-parameters": "Parameters",
    "listing": "A simple listing",
    "listing-disposition": "Disposition",
    "listing-concentrations": "Drug concentrations",
    "listing-adverse-events": "Adverse events",
    "listing-laboratory": "Laboratory values",
    "listing-ecg": "ECG results",
    "listing-pages": "Subjects on one page",
    "column-pages": "Columns on each page",
    "spanning-headers": "Headers over columns",
    "footnotes-symbols": "Footnotes and symbols",
    "header-line": "One line under the headers",
    "wide-table": "A wide table",
    "several-outputs": "Several outputs in one file",
    "timetable": "A train timetable",
}
"""Short names for the menu, which stand below the name of their group: "By severity"
below "Adverse events". An example that is not here has its title in the menu."""
REFERENCE = {
    "starting": (
        "Create a report",
        "Turn a data frame, a table of `great_tables`, a plot or a list of them into a "
        "report.",
        "report one_page html",
    ),
    "texts": (
        "Texts around the table",
        "Set the title, the footnotes and the lines at the edge of the paper.",
        "title add_footnote page_header page_footer",
    ),
    "labels": (
        "Headers and labels",
        "Name the columns, the rows, the row groups and the statistics.",
        "column_headers row_labels row_groups stat_labels",
    ),
    "look": (
        "Cells and lines",
        "Set colours, decimals, lines and empty lines, and print other words or dates.",
        "cells precision borders blank_lines replace_text formats no_data",
    ),
    "themes": (
        "Themes",
        "Give all tables one look, and choose the font.",
        "theme own_theme",
    ),
    "pages": (
        "Pages",
        "Set the paper, and where a table goes on on the next page.",
        "page page_breaks",
    ),
    "saving": (
        "Save and check",
        "Write files, and get the printed values for checking.",
        "save frame to_gt",
    ),
    "helpers": (
        "Helpers, sample data and errors",
        "Call your own function, format single words, and handle errors.",
        "pipe markdown data errors",
    ),
}
"""The groups of the API reference, in the order in which a report is written."""
SAMPLES = ["demographics", "adverse_events", "vital_signs", "blood_pressure_by_sex"]
KINDS = {"pdf": "PDF", "docx": "Word", "rtf": "RTF", "xlsx": "Excel", "md": "Markdown"}


# ---- what the package makes -------------------------------------------------


class Made(dict[str, str]):
    """Finished HTML, by the word that stands for it in the Markdown.

    The tables are put in after the site is made, so nothing reads or changes them.
    """

    def put(self, html: str, stem: str) -> str:
        word = f"MADE-{stem}-{len(self)}-END"
        self[word] = html
        return word


def table(report: tr.Report) -> str:
    """The table as it is, on the background of the site."""
    html = str(report._repr_html_()).replace("background:#FFFFFF;color:#000000;", "")
    html = html.replace('style="color:#000000;padding', 'style="padding')
    html = re.sub(r"([\w-]+):([^;\"]*?)(#[0-9A-F]{6})", _night, html)
    # Without a class, the site puts a table in a box of its own, with a scrollbar.
    html = html.replace("<table ", '<table class="is-made" ')
    html = f'<div class="made">{html}</div>'
    if "trp-bar" in html:  # It has buttons of its own.
        return html
    return part(html, "rows") if html.count("<tr") > LONG else html


def _night(found: re.Match[str]) -> str:
    """A colour with a second one for the dark site: dark cells with light text."""
    name, before, color = found.groups()
    r, g, b = (int(color[i : i + 2], 16) / 255 for i in (1, 3, 5))
    hue, light, much = colorsys.rgb_to_hls(r, g, b)
    if name.startswith("background"):
        light, much = 0.2 + (1 - light) * 0.25, much * 0.6
    elif name == "color":
        light = 0.95 if light > 0.75 else 0.92 - light * 0.4
    else:
        light = 0.92 - light * 0.74
    dark = "".join(
        f"{round(x * 255):02X}" for x in colorsys.hls_to_rgb(hue, light, much)
    )
    return f"{name}:{before}light-dark({color},#{dark})"


def part(html: str, what: str) -> str:
    """The top of something long, with a button for the rest."""
    key = f"all-{what}-{len(html)}"
    return (
        f'<div class="long" markdown><input type="checkbox" id="{key}">\n\n{html}'
        f'\n\n<label for="{key}">Show all {what}</label></div>'
    )


def listing(code: str) -> str:
    block = f"```python\n{code.strip()}\n```"
    return part(block, "lines") if code.count("\n") > LONG else block


def view(report: tr.Report, stem: Path) -> str:
    """The table, or its pages if it says something that only pages have."""
    said = {name: words for name, _, words in report._steps}
    pages = "page_header" in said or "page_footer" in said or len(report._ready()) > 1
    pages = pages or "column_groups" in said.get("page_breaks", {})
    return sheets(report, stem) if pages else table(report)


def sheets(report: tr.Report, stem: Path) -> str:
    """Pictures of the first pages, without the empty edges."""
    pdf = io.BytesIO()
    report.save(pdf, format="pdf")
    file = pypdfium2.PdfDocument(pdf.getvalue())
    out = []
    for i in range(min(len(file), PAGES)):
        page = file[i].render(scale=2.2).to_pil().convert("RGB")
        left, top, right, low = _used(page)
        # The same on both sides, so that a table in the centre stays there.
        edge = min(left, page.width - right)
        page = page.crop((edge, top, page.width - edge, low))
        page.save(f"{stem}-{i + 1}.png", optimize=True)
        about = f"Page {i + 1} of {len(file)}"
        # As large as on paper: 2.2 dots for a point, and 96 pixels for an inch.
        width = round(page.width / 2.2 * 96 / 72)
        out.append(
            f'<img class="sheet" src="{stem.name}-{i + 1}.png" alt="{about}" '
            f'width="{width}">'
        )
    return "".join(out)


def _used(page: Image.Image) -> tuple[int, int, int, int]:
    """The part of a page that is not empty, with a little room around it."""
    blank = Image.new("RGB", page.size, "white")
    left, top, right, low = ImageChops.difference(page, blank).getbbox() or (0, 0, 9, 9)
    return (
        max(0, left - 9),
        max(0, top - 9),
        min(page.width, right + 9),
        min(page.height, low + 9),
    )


# ---- README -----------------------------------------------------------------


def readme() -> None:
    """Run the code of README.md, and make the pictures that it shows."""
    into = OUT / "readme"
    into.mkdir()
    text = (ROOT / "README.md").read_text("utf-8")
    said: dict[str, object] = {}
    part = r"```python\n(.*?)```\n\n<img src=\"[^\"]*/readme/([\w-]+)\.png\""
    found = re.findall(part, text, re.S)
    if len(found) != text.count("```python"):
        sys.exit("README.md: a Python block has no picture after it")
    with contextlib.chdir(tempfile.mkdtemp()):
        for code, name in found:
            _run(code, said, f"README.md, {name}")
            pdf = io.BytesIO()
            said["report"].save(pdf, format="pdf")
            file = pypdfium2.PdfDocument(pdf.getvalue())
            pages = [
                file[i].render(scale=2).to_pil().convert("RGB")
                for i in range(min(len(file), 2))
            ]
            # A small table alone on its page is shown without the empty paper.
            left, _, right, _ = _used(pages[0])
            small = right - left < pages[0].width / 2
            sheet = pages[0].crop(_used(pages[0])) if small else _side_by_side(pages)
            sheet.save(into / f"{name}.png", optimize=True)


def _side_by_side(pages: list[Image.Image]) -> Image.Image:
    """Whole sheets of paper, on grey so that their edges can be seen."""
    gap = 40
    wide = sum(page.width + gap for page in pages) + gap
    sheet = Image.new("RGB", (wide, pages[0].height + 2 * gap), "#d8dcda")
    for i, page in enumerate(pages):
        sheet.paste(page, (gap + i * (page.width + gap), gap))
    return sheet


# ---- examples ---------------------------------------------------------------


def example(name: str) -> tuple[str, list[list[str]], str, Made]:
    """Run one file, and write its page. Gives title, outputs, warnings, HTML."""
    source = DOCS / "examples" / f"{name}.py"
    code = source.read_text("utf-8")
    title, _, words = (ast.get_docstring(ast.parse(code)) or "").partition("\n\n")
    code = code.split('"""', 2)[2].strip()
    into, made = OUT / "examples", Made()
    saved: list[tr.Report] = []
    save = tr.Report.save

    def keep(self: tr.Report, *files: str) -> tr.Report:
        saved.append(self)
        return save(self, *files)

    with contextlib.chdir(into), warnings.catch_warnings(record=True) as seen:
        warnings.simplefilter("always")
        with mock.patch.object(tr.Report, "save", keep):
            runpy.run_path(str(source), run_name=name)
    told = [str(w.message) for w in seen if w.category is tr.ReportWarning]
    shutil.copy(source, into)
    # The page of the site has the name of the Markdown file, so that one waits.
    (into / f"{name}.md").rename(into / f"{name}.md.txt")
    files = "".join(
        f'<a href="{name}.{kind}" download>{label}</a>\n'
        for kind, label in {**KINDS, "py": "Python"}.items()
    )
    files = made.put(f'<p class="files">Download it as {files}</p>', f"files-{name}")
    code = code.replace("  # fmt: skip", "")
    data, cut, chain = code.rpartition("\nreport = (")
    figure = "tr.Report(plot)" in code
    mark = "f" if figure else "t"
    mark = "l" if name.startswith("listing") else mark
    front = f"---\nhide: [toc]\nicon: lucide/square-letter-{mark}\n---"
    parts = [f"{front}\n\n# {title}", words]
    if cut:
        what = "figure" if figure else "table"
        what = "page" if "tr.one_page(" in chain else what
        parts += [listing(data), f"Make the {what}:"]
    parts.append(listing(cut + chain))
    parts.append(made.put(view(saved[-1], into / name), f"examples-{name}"))
    parts.append(files)
    if told:
        lines = "\n".join(f"- {_plain(text)}" for text in dict.fromkeys(told))
        parts.append(f"## What the package warns about\n\n{lines}")
    (into / f"{name}.md").write_text("\n\n".join(parts), "utf-8")
    rows = [_row(name, title, one) for one in saved[-1]._ready()]
    return title, rows, "; ".join(told), made


def _plain(text: str) -> str:
    """Text of a program, as it is, in Markdown."""
    return re.sub(r"([\\`*_{}\[\]<>#~^$|])", r"\\\1", text)


def _row(name: str, title: str, one: Any) -> list[str]:
    """A line of the list of outputs: title, kind, population. The number of the table
    is left out, because each company numbers in its own way."""
    first, *more = [*_titles(one), ""]
    kind = re.match(r"(Table|Figure|Listing) \d", first)
    if not kind:
        return [f"[{title}]({name}.md)", "Table", ""]
    says = [line for line in more if line]
    return [f"[{says[0]}]({name}.md)", kind[1], says[1] if len(says) > 1 else ""]


def _titles(one: Any) -> list[str]:
    return ["".join(run.text for run in line.text) for line in one.pages()[0].titles]


def outputs(shown: dict[str, tuple]) -> str:
    """All examples, as the list of outputs in an analysis plan."""
    out = []
    for part, groups in EXAMPLES.items():
        out.append(f"## {part}")
        for group, names in groups.items():
            rows = [row for name in names.split() for row in shown[name][1]]
            out.append(f'### {group}\n\n<div class="outputs" markdown>\n')
            out.append("| Title | Kind | Population |\n|---|---|---|")
            out[-1] += "".join(f"\n| {' | '.join(row)} |" for row in rows)
            out.append("</div>")
    return "\n\n".join(out)


def menu(shown: dict[str, tuple]) -> str:
    """The examples, and the reference with a page that opens each group."""
    out = ["  - Examples:\n"]
    for part, groups in EXAMPLES.items():
        out.append(f"      - {part}:\n")
        if len(out) == 2:
            out.append("          - examples/index.md\n")
        for group, names in groups.items():
            out.append(f'          - "{group}":\n')
            for name in names.split():
                short = MENU.get(name, shown[name][0])
                out.append(f'              - "{short}": examples/{name}.md\n')
    out.append("  - API reference:\n      - API reference:\n")
    out.append("          - reference/index.md\n")
    for file, (group, _, names) in REFERENCE.items():
        out.append(f"          - {group}:\n              - reference/{file}/index.md\n")
        for name in names.split():
            out.append(f'              - "{_called(name)}": reference/{name}.md\n')
    out.append("      - Releases:\n          - changelog.md\n")
    return "".join(out)


# ---- the pages that open the reference ----------------------------------------


def _called(name: str) -> str:
    """``Report.page`` for a step, ``html`` for a function: the path without the name
    of the package, which only the title of the page has."""
    return f"Report.{name}" if hasattr(tr.Report, name) else _public(name)


def reference() -> dict[str, str]:
    """A box for each group on the first page, and a page for each group."""
    boxes, pages = [], {}
    for file, (group, about, names) in REFERENCE.items():
        links = [(f"[`{_called(n)}`]({{}}{n}.md)", _first(n)) for n in names.split()]
        boxes.append(f"- [{group}]({file}/index.md)\n")
        boxes += [f"    - {link.format('')}\n" for link, _ in links]
        rows = "".join(f"| {link.format('../')} | {says} |\n" for link, says in links)
        pages[f"{file}/index"] = f"# {group}\n\n{about}\n\n" + (
            '<div class="functions" markdown>\n\n| Name | What it does |\n|---|---|\n'
            f"{rows}\n</div>\n"
        )
    pages["index"] = f'<div class="boxes" markdown>\n\n{"".join(boxes)}\n</div>'
    return pages


def _first(name: str) -> str:
    """The first sentence of what a function says about itself."""
    if name == "data":
        return "Example data frames from a public study."
    if name == "errors":
        return "The errors and the warning of this package."
    what = getattr(tr.Report, name, None) or getattr(tr, _public(name))
    says = " ".join((inspect.getdoc(what) or "").split("\n\n")[0].split())
    return re.split(r"(?<=\.) |: ``", says.replace("::", "."))[0].replace("``", "`")


# ---- pages with code --------------------------------------------------------

_BLOCK = re.compile(
    r"^( *)```(?:python|\{\.python ([^}]*)\})\n(.*?)^\1```\n", re.M | re.S
)


def page(path: Path) -> Made:
    """Run the blocks of one page in order, and put what they make below them.

    ``.pages`` always shows pages and not the table, ``.error`` the message of an error,
    ``.quiet`` only what the code makes, ``.same`` only the code, because the table is
    on the page already, and ``.skip`` is not run.
    """
    text = (DOCS / path).read_text("utf-8")
    into, stem = OUT / path.parent, str(path.with_suffix("")).replace("/", "-")
    said: dict[str, object] = {"__name__": path.stem}
    made = Made()

    def run(found: re.Match[str]) -> str:
        space, marks = found[1], found[2] or ""
        code = textwrap.dedent(found[3])
        lines = re.search(r'hl_lines="[^"]*"', marks)
        out = [f"```python {lines[0] if lines else ''}\n{code}```"]
        if ".quiet" in marks:
            out = []
        if ".skip" not in marks:
            where = f"{path}, block {len(made) + 1}"
            try:
                value, printed = _run(code, said, where)
            except tr.ReportError as error:
                if ".error" not in marks:
                    raise
                value, printed = None, f"{type(error).__name__}: {error}\n"
            else:
                if ".error" in marks:
                    raise SystemExit(f"{where} gives no error")
            if printed:
                html = escape(printed).replace("\n", "<br>")
                out.append(made.put(f'<p class="says">{html}</p>', stem))
            if isinstance(value, tr.Report) and ".same" not in marks:
                show = (
                    sheets(value, into / f"{path.stem}-{len(made)}")
                    if ".pages" in marks
                    else view(value, into / f"{path.stem}-{len(made)}")
                )
                out.append(made.put(show, stem))
        return textwrap.indent("\n\n".join(out), space) + "\n"

    with contextlib.chdir(into), warnings.catch_warnings():
        warnings.simplefilter("error")
        text = _BLOCK.sub(run, text)
    if "{{signature}}" in text:
        text = text.replace("{{signature}}", signature(path.stem))
    if "{{theme}}" in text:
        text = text.replace("{{theme}}", members(["font"], tr.Theme, "Theme"))
    if "{{data}}" in text:
        text = text.replace("{{data}}", members(SAMPLES, tr.data, "tr.data"))
    if "{{errors}}" in text:
        errors = ["ReportError", "TablesError", "ReportWarning"]
        text = text.replace("{{errors}}", members(errors, tr, "tabreport"))
    for name in re.findall(r"^\{\{(.+\.svg)\}\}$", text, re.M):
        # In the page itself, so that it has the colours of the page.
        picture = (DOCS / path.parent / name).read_text("utf-8")
        text = text.replace(
            f"{{{{{name}}}}}", made.put(f'<div class="made">{picture}</div>', stem)
        )
    (OUT / path).write_text(text, "utf-8")
    return made


def _run(code: str, said: dict[str, object], where: str) -> tuple[object, str]:
    """The value of the last line, and what was printed."""
    tree = ast.parse(code)
    last = tree.body.pop() if isinstance(tree.body[-1], ast.Expr) else None
    printed = io.StringIO()
    with contextlib.redirect_stdout(printed):
        exec(compile(tree, where, "exec"), said)
        value = None
        if isinstance(last, ast.Expr):
            value = eval(compile(ast.Expression(last.value), where, "eval"), said)
    return value, printed.getvalue()


# ---- reference --------------------------------------------------------------

_KINDS = (
    ("IntoDataFrame", "`DataFrame`"),
    ("Mapping", "`dict`"),
    ("Sequence", "`list`"),
    ("Callable", "function"),
    (r"os\.PathLike", "`Path`"),
    (r"IO\[bytes\]", "binary file object"),
    ("SupportsReport", "object with `__tabreport__()`"),
    ("Any", "any value"),
)
"""A type of the code, and the word for it in the list of the parameters.

The call above the list has the exact types, as a type checker reads them. The list
says what you write: ``dict`` and not ``Mapping``. These are the names that Python
itself uses, so they are the same in an error message and in other documentation.
"""


def kind(said: str, needed: bool) -> str:
    """``str or list[str]``, from the type of a parameter."""
    if not needed:  # The default says it already.
        said = said.replace(" | None", "")
    words = []
    for one in _split(said):
        if one.startswith("Literal["):
            words += [f'`"{word}"`' for word in re.findall(r"'([^']*)'", one)]
            continue
        words.append(next((w for pattern, w in _KINDS if re.match(pattern, one)), ""))
        words[-1] = words[-1] or f"`{one}`"
        if found := re.fullmatch(r"Sequence\[(str|int|float)\]", one):
            words[-1] = f"`list[{found[1]}]`"
    *some, last = dict.fromkeys(words)
    return f"{', '.join(some)} or {last}" if some else last


def _split(said: str) -> list[str]:
    """``A | B[C | D]`` as ``A`` and ``B[C | D]``."""
    out, deep = [""], 0
    for one in said:
        deep += (one == "[") - (one == "]")
        if one == "|" and not deep:
            out.append("")
        else:
            out[-1] += one
    return [one.strip() for one in out]


def call(path: str, what: Any, code: str = "") -> str:
    """How a function is called, with the types and defaults that it really has."""
    if isinstance(what, property):
        back = _types(inspect.signature(what.fget).return_annotation)
        return _call(path, None, back, code)
    here = inspect.signature(what)
    rows, named = [], False
    for key, one in here.parameters.items():
        if key == "self":
            continue
        star = {one.VAR_POSITIONAL: "*", one.VAR_KEYWORD: "**"}.get(one.kind, "")
        if one.kind is one.KEYWORD_ONLY and not named:
            rows.append("<span>*,</span>")  # From here on, each one needs its name.
        named = named or one.kind in (one.KEYWORD_ONLY, one.VAR_POSITIONAL)
        row = f"{star}<b>{key}</b>"
        if one.annotation is not one.empty:
            row += f": <i>{_types(one.annotation)}</i>"
        if one.default is not one.empty:
            text = repr(one.default)
            text = json.dumps(one.default) if isinstance(one.default, str) else text
            row += f" = {escape(text, quote=False)}"
        rows.append(f"<span>{row},</span>")
    back = "" if inspect.isclass(what) else _types(here.return_annotation)
    return _call(path, rows, back, code)


def _call(path: str, rows: list[str] | None, back: str, code: str) -> str:
    before, _, name = path.rpartition(".")
    line = f"{before}{'.' * bool(before)}<strong>{name}</strong>"
    if rows is not None:
        line += f"({''.join(rows)})" if rows else "()"
    if back:
        line += f" \u2192 <i>{back}</i>"
    if code:
        line += f'<a class="source" href="{code}">[source]</a>'
    return f'<div class="call"><code>{line}</code></div>'


def _types(said: Any) -> str:
    """The types as Python writes them, with the quotes of this website."""
    said = said if isinstance(said, str) else getattr(said, "__name__", str(said))
    return escape(said.replace("'", '"'), quote=False)


def _source(what: Any) -> str:
    """The place of a function on GitHub."""
    what = what.fget if isinstance(what, property) else what
    lines, first = inspect.getsourcelines(what)
    file = Path(inspect.getsourcefile(what) or "").relative_to(ROOT)
    return f"{REPO}/blob/main/{file}#L{first}-L{first + len(lines) - 1}"


def signature(name: str) -> str:
    """The page of a function: the call, its text, parameters, result and errors."""
    step = hasattr(tr.Report, name)
    what = getattr(tr.Report, name) if step else getattr(tr, _public(name))
    path = _called(name)
    line = call(path if "." in path else f"tabreport.{path}", what, _source(what))
    return f"# `tabreport.{path}`\n\n{line}\n\n{explained(what, name)}"


def explained(what: Any, name: str, head: str = "##") -> str:
    """What the docstring says, as Markdown."""
    said = sections(inspect.getdoc(what) or "")
    out = [_linked(said["text"], name)]
    if says := entries(said.get("Args", "")):
        words = inspect.signature(what).parameters
        rows = []
        for key, one in words.items():
            if key == "self":
                continue
            star = {one.VAR_POSITIONAL: "*", one.VAR_KEYWORD: "**"}.get(one.kind, "")
            about = _linked(says.pop(key), name)
            about, default = [*re.split(r"\bDefault:\s", about, maxsplit=1), ""][:2]
            if default:
                default = " ".join(default.split()).removesuffix(".")
            elif one.default not in (one.empty, None):
                default = f"`{_value(one.default)}`"
            if default:
                default = f' <span class="default">Default: {default}</span>'
            needed = one.default is one.empty
            rows.append(
                f'`{star}{key}` <span class="kind">{kind(one.annotation, needed)}'
                f"</span>{default}\n:   {_block(about)}\n"
            )
        if says:
            sys.exit(f"{name}: these parameters do not exist: {list(says)}")
        inside = "\n".join(rows)
        out.append(f"{head} Parameters")
        out.append(f'<div class="parameters" markdown>\n\n{inside}\n</div>')
    nothing = "A new report." if isinstance(what, type) else "`None`"
    out.append(f"{head} Returns\n\n{_linked(said.get('Returns', nothing), name)}")
    if raises := entries(said.get("Raises", "")):
        lines = [
            f"[`{error}`](errors.md)\n:   {_block(_linked(why, name))}\n"
            for error, why in raises.items()
        ]
        out.append(f"{head} Raises")
        out.append(
            '<div class="parameters" markdown>\n\n' + "\n".join(lines) + "\n</div>"
        )
    return "\n\n".join(out) + "\n"


def sections(doc: str) -> dict[str, str]:
    """The text of a docstring, and each of its parts such as ``Args``.

    The website has its own examples, which are longer.
    """
    parts = re.split(r"^(Args|Returns|Raises|Examples):\n", doc, flags=re.M)
    out = {"text": parts[0].strip()}
    for name, words in zip(parts[1::2], parts[2::2], strict=True):
        out[name] = textwrap.dedent(words).strip()
    return out


def entries(words: str) -> dict[str, str]:
    """``name: text``, where the text can have more lines and a list."""
    found = re.findall(r"^\*{0,2}(\w+): (.*(?:\n(?:    .*|(?=\n)))*)", words, re.M)
    return {
        name: "\n".join(line.removeprefix("    ") for line in about.split("\n")).strip()
        for name, about in found
    }


def _block(words: str) -> str:
    """Text that belongs to a word of a list, with all its lines moved in."""
    return textwrap.indent(words.strip(), "    ").lstrip()


def _linked(words: str, name: str) -> str:
    """Markdown, where the name of a function leads to its page."""
    words = words.replace("::\n", ":\n").replace("``", "`")
    pages = {n for _, _, names in REFERENCE.values() for n in names.split()}

    def link(found: re.Match[str]) -> str:
        page = {"Report": "report", "Theme": "own_theme"}.get(found[1], found[1])
        if page not in pages or page == name:
            return found[0]
        return f"[{found[0]}]({page}.md)"

    code = r"`(?:tr\.|Report\.)?(\w+)\(\)`"
    return re.sub(code, link, words)


def _value(value: Any) -> str:
    return json.dumps(value) if isinstance(value, str) else repr(value)


def members(names: list[str], home: Any, path: str) -> str:
    """Several small functions or classes on one page."""
    out = []
    for name in names:
        what = getattr(home, name)
        said, code = sections(inspect.getdoc(what) or ""), _source(what)
        out.append(f"## `{name}`")
        if inspect.isclass(what):
            base = what.__mro__[1].__name__
            out.append(_call(f"{path}.{name}", [f"<i>{base}</i>"], "", code))
        else:
            out.append(call(f"{path}.{name}", what, code))
        out.append(_linked(said["text"], name))
        if "Returns" in said:
            out.append(f"**Returns:** {_linked(said['Returns'], name)}")
    return "\n\n".join(out)


def _public(name: str) -> str:
    return {"report": "Report", "own_theme": "Theme"}.get(name, name)


# ---- everything -------------------------------------------------------------


def main() -> None:
    check_names.main()
    shutil.rmtree(SITE, ignore_errors=True)
    skip = shutil.ignore_patterns("*.py", "LICENSE", "mkdocs.yml")
    shutil.copytree(DOCS, OUT, ignore=skip)
    skill = str(OUT / "tabreport-skill")
    shutil.make_archive(skill, "zip", ROOT / "skills", "tabreport")
    (OUT / "examples").mkdir(exist_ok=True)
    names = _names()
    files = {path.stem for path in (DOCS / "examples").glob("*.py")}
    if files != set(names):
        sys.exit(f"Not in a group of examples: {files ^ set(names)}")
    pages = [path.relative_to(DOCS) for path in DOCS.rglob("*.md")]
    readme()
    made = Made()
    with ProcessPoolExecutor(3) as pool:
        done = pool.map(page, pages)
        shown = dict(zip(names, pool.map(example, names), strict=True))
        for more in (*done, *(one[3] for one in shown.values())):
            made.update(more)
    for name, one in shown.items():
        if one[2]:
            print(f"{name}: {one[2][:200]}")
    file = OUT / "examples/index.md"
    text = file.read_text("utf-8").replace("{{outputs}}", outputs(shown))
    file.write_text(text, "utf-8")
    for name, text in reference().items():
        file = OUT / f"reference/{name}.md"
        file.parent.mkdir(exist_ok=True)
        if name == "index":
            text = file.read_text("utf-8").replace("{{boxes}}", text)
        file.write_text(text, "utf-8")
    described = findable.describe(OUT)
    config = (DOCS / "mkdocs.yml").read_text("utf-8")
    config = config.replace("  # lists\n", menu(shown))
    (SITE / "mkdocs.yml").write_text(config, "utf-8")
    built = subprocess.run(
        [Path(sys.executable).parent / "zensical", "build", "-f", SITE / "mkdocs.yml"],
        capture_output=True,
        text=True,
    )
    if built.returncode or "No issues found" not in built.stdout + built.stderr:
        sys.exit(built.stdout + built.stderr)
    fill(made)
    about = tomllib.loads((ROOT / "pyproject.toml").read_text("utf-8"))["project"]
    web = about["urls"]["Homepage"]
    words = findable.llms(about["name"], about["description"], web, described)
    (SITE / "_site/llms.txt").write_text(words, "utf-8")
    for file in (SITE / "_site/examples").glob("*.md.txt"):
        file.rename(file.with_suffix(""))
    print(f"Open {SITE / '_site/index.html'}")


def fill(made: Made) -> None:
    """Put the finished HTML in the place of its words."""
    left = dict(made)
    # A new look gets a new address, so that no browser shows an old one.
    look = hashlib.sha1((DOCS / "style.css").read_bytes()).hexdigest()[:8]
    word = re.compile(r"(?:<p>)?(MADE-[\w-]+?-END)(?:</p>)?")
    for file in (SITE / "_site").rglob("*.html"):
        text = file.read_text("utf-8")
        new = word.sub(lambda found: left.pop(found[1]), text)
        new = new.replace('style.css">', f'style.css?{look}">')
        if file.parent.name == "examples":  # The menu is short, the title is not.
            head = re.search(r"<h1[^>]*>(.*?)<a ", new, re.S)
            title = re.search(r"<title>.* - ", new)
            new = new.replace(title[0], f"<title>{head[1]} - ")
        if new != text:
            file.write_text(new, "utf-8")
    index = SITE / "_site/search.json"
    index.write_text(word.sub("", index.read_text("utf-8")), "utf-8")
    if left:
        sys.exit(f"Not on any page: {list(left)}")


def _names() -> list[str]:
    return [
        n for groups in EXAMPLES.values() for g in groups.values() for n in g.split()
    ]


if __name__ == "__main__":
    main()
