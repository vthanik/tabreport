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
import warnings
from concurrent.futures import ProcessPoolExecutor
from html import escape
from pathlib import Path
from typing import Any
from unittest import mock

import matplotlib
import pypdfium2
from PIL import Image, ImageChops

import tabular_report as tr

matplotlib.use("Agg")  # Plots need no window.

ROOT = Path(__file__).parents[1]
DOCS, SITE = ROOT / "docs", ROOT / "site"
REPO = "https://github.com/vthanik/tabular-report"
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
        "Vital signs and ECG": "vital-signs ecg figure",
        "Pharmacokinetics": "pk-parameters",
        "Listings": "listing listing-disposition listing-concentrations "
        "listing-adverse-events listing-laboratory listing-pages column-pages "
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
own. In each section the tables come first, then the figures."""
REFERENCE = {
    "starting": (
        "Start a report",
        "Give your table or your picture to the package. You get a report, and "
        "everything else is a step behind it.",
        "report figure",
    ),
    "texts": (
        "Titles, headings and notes",
        "The words above and below the table, and above its columns.",
        "title big_n spanners footnote",
    ),
    "rows": (
        "Rows and cells",
        "Which rows belong together, and how cells look.",
        "groups style",
    ),
    "pages": (
        "Pages",
        "Paper, margins and lines, and where a new page starts.",
        "page split_by view",
    ),
    "saving": (
        "Save and check",
        "Write the files, and take the printed values to check them.",
        "save save_all frame",
    ),
    "helpers": (
        "Use again and try out",
        "One look for all your tables, and small tables to practise with.",
        "pipe journal markdown data",
    ),
}
"""The groups of the API reference, in the order in which a report is written."""
KINDS = {"pdf": "PDF", "docx": "Word", "rtf": "RTF", "md": "Markdown"}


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


def view(report: tr.Report | list[tr.Report], stem: Path) -> str:
    """The table, or its pages if it says something that only pages have."""
    if isinstance(report, list):
        return sheets(report, stem)
    says = report._says
    pages = says.page_header or says.page_footer or says.continuation
    pages = pages or says.own_notes or says.rows_per_page or says.panels != 1
    return sheets(report, stem) if pages else table(report)


def sheets(report: tr.Report | list[tr.Report], stem: Path) -> str:
    """Pictures of the first pages, without the empty edges."""
    pdf = io.BytesIO()
    tr.save(report if isinstance(report, list) else [report], pdf, format="pdf")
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
    saved: list[tr.Report | list[tr.Report]] = []
    save, save_all = tr.Report.save, tr.save

    def keep(self: tr.Report, *files: str) -> tr.Report:
        saved.append(self)
        return save(self, *files)

    def keep_all(reports: list[tr.Report], *files: str) -> None:
        saved.append(reports)
        save_all(reports, *files)

    with contextlib.chdir(into), warnings.catch_warnings(record=True) as seen:
        warnings.simplefilter("always")
        one = mock.patch.object(tr.Report, "save", keep)
        with one, mock.patch.object(tr, "save", keep_all):
            runpy.run_path(str(source), run_name=name)
    told = [str(w.message) for w in seen if w.category is tr.TabularReportWarning]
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
    parts = [f"---\nhide: [toc]\n---\n\n# {title}", words]
    if cut:
        what = "figure" if "tr.figure(" in chain else "table"
        parts += [listing(data), f"Make the {what}:"]
    parts.append(listing(cut + chain))
    parts.append(made.put(view(saved[-1], into / name), f"examples-{name}"))
    parts.append(files)
    if told:
        lines = "\n".join(f"- {_plain(text)}" for text in dict.fromkeys(told))
        parts.append(f"## What the package warns about\n\n{lines}")
    (into / f"{name}.md").write_text("\n\n".join(parts), "utf-8")
    last = saved[-1]
    rows = [
        _row(name, title, one) for one in (last if isinstance(last, list) else [last])
    ]
    return title, rows, "; ".join(told), made


def _plain(text: str) -> str:
    """Text of a program, as it is, in Markdown."""
    return re.sub(r"([\\`*_{}\[\]<>#~^$|])", r"\\\1", text)


def _row(name: str, title: str, report: tr.Report) -> list[str]:
    """A line of the list of outputs: title, kind, population. The number of the table
    is left out, because each company numbers in its own way."""
    first, *more = [*report._says.titles, ""]
    kind = re.match(r"(Table|Figure|Listing) \d", first)
    if not kind:
        return [f"[{title}]({name}.md)", "Table", ""]
    says = [str(line).strip("*") for line in more if line]
    return [f"[{says[0]}]({name}.md)", kind[1], says[1] if len(says) > 1 else ""]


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


def menu() -> str:
    """The examples, and the reference with a page that opens each group."""
    out = ["  - Examples:\n"]
    for part, groups in EXAMPLES.items():
        out.append(f"      - {part}:\n")
        if len(out) == 2:
            out.append("          - examples/index.md\n")
        for group, names in groups.items():
            files = ", ".join(f"examples/{name}.md" for name in names.split())
            out.append(f'          - "{group}": [{files}]\n')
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
    """``Report.page`` for a step, ``figure`` for a function: the path without the name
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
        return "Small tables from a public study, to try things with."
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
    ``.quiet`` only what the code makes, and ``.skip`` is not run.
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
            except tr.TabularReportError as error:
                if ".error" not in marks:
                    raise
                value, printed = None, f"{type(error).__name__}: {error}\n"
            else:
                if ".error" in marks:
                    raise SystemExit(f"{where} gives no error")
            if printed:
                html = escape(printed).replace("\n", "<br>")
                out.append(made.put(f'<p class="says">{html}</p>', stem))
            if isinstance(value, tr.Report):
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

_WORDS = (
    (r"Literal\[(.*?)\]", lambda m: re.sub(r"'(.*?)'", r'`"\1"`', m[1])),
    (r"Mapping\[(?:[^\[\]]|\[[^\[\]]*\])*\]", "dictionary"),
    (r"tuple\[int, int\]", "two whole numbers"),
    (r"Sequence\[.*?\]\]?", "list"),
    (r"Callable\[.*\]", "function"),
    (r"os\.PathLike\[str\]", "path"),
    (r"IO\[bytes\]", "open file"),
    (r"\bstr\b", "text"),
    (r"\bfloat\b", "number"),
    (r"\bint\b", "whole number"),
    (r"\bbool\b", "True, False"),
    (r"\bAny\b", "any value"),
    (r" \| ", ", "),
)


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
    """How a function is called, what it says about itself, its parameters, and what
    comes back."""
    step = hasattr(tr.Report, name)
    what = getattr(tr.Report, name) if step else getattr(tr, _public(name))
    text, _, args = (inspect.getdoc(what) or "").partition("\nArgs:\n")
    says = dict(re.findall(r"^    (\w+): (.*(?:\n        .*)*)", args, re.M))
    words = {} if isinstance(what, property) else inspect.signature(what).parameters
    rows = []
    for key, one in words.items():
        if key == "self" or not args:
            continue
        star = {one.VAR_POSITIONAL: "*", one.VAR_KEYWORD: "**"}.get(one.kind, "")
        kind = str(one.annotation)
        for pattern, plain in _WORDS:
            kind = re.sub(pattern, plain, kind)
        if name != "view":  # Its rows are a number.
            kind = _KINDS.get(key, kind)
        if " or " not in kind:
            kind = re.sub(r", (?=[^,]*$)", " or ", kind)
        about = " ".join(says.pop(key).split())
        about, _, default = about.partition(" Default: ")
        if default:
            default = default.removesuffix(".")
        elif one.default not in (one.empty, None):
            default = f"`{json.dumps(one.default)}`".replace("`false`", "`False`")
        if default:
            default = f' <span class="default">Default: {default}</span>'
        rows.append(
            f'`{star}{key}` <span class="kind">{kind}</span>{default}\n:   {about}\n'
        )
    if says:
        sys.exit(f"{name}: these parameters do not exist: {list(says)}")
    path = _called(name)
    line = call(path if "." in path else f"tabular_report.{path}", what, _source(what))
    text = text.replace("::\n", ":\n")
    out = f"# `tabular_report.{_called(name)}`\n\n{line}\n\n{text}\n"
    if rows:
        out += '\n## Parameters\n\n<div class="parameters" markdown>\n\n'
        out += "\n".join(rows) + "\n</div>\n"
    return f"{out}\n## Returns\n\n{_BACK.get(name, _BACK['step'])}\n"


_BACK = {
    "step": "The report with this change. Write the next step behind it. The report "
    "that you had before stays as it was.",
    "report": "A report. In a notebook it shows itself. Write steps behind it to "
    "change it, and [`.save()`](save.md) to make a file.",
    "figure": "A report, as [`tr.Report()`](report.md) gives it.",
    "save": "Nothing. The files are in your folder.",
    "save_all": "Nothing. The file is in your folder.",
    "frame": "A data frame of texts, of the kind that you gave: pandas or Polars.",
}
_KINDS = {
    "data": "data frame or great_tables table",
    "rows": "dictionary, condition or function",
    "cells": "condition or function",
}


def _public(name: str) -> str:
    return {"report": "Report", "save_all": "save"}.get(name, name)


# ---- everything -------------------------------------------------------------


def main() -> None:
    shutil.rmtree(SITE, ignore_errors=True)
    skip = shutil.ignore_patterns("*.py", "LICENSE", "mkdocs.yml")
    shutil.copytree(DOCS, OUT, ignore=skip)
    (OUT / "examples").mkdir(exist_ok=True)
    names = _names()
    files = {path.stem for path in (DOCS / "examples").glob("*.py")}
    if files != set(names):
        sys.exit(f"Not in a group of examples: {files ^ set(names)}")
    pages = [path.relative_to(DOCS) for path in DOCS.rglob("*.md")]
    readme()
    made = Made()
    with ProcessPoolExecutor(6) as pool:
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
    config = (DOCS / "mkdocs.yml").read_text("utf-8").replace("  # lists\n", menu())
    (SITE / "mkdocs.yml").write_text(config, "utf-8")
    built = subprocess.run(
        [Path(sys.executable).parent / "zensical", "build", "-f", SITE / "mkdocs.yml"],
        capture_output=True,
        text=True,
    )
    if built.returncode or "No issues found" not in built.stdout + built.stderr:
        sys.exit(built.stdout + built.stderr)
    fill(made)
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
