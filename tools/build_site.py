"""Build the website: ``python tools/build_site.py``, then open site/_site/index.html.

Every example and every ``python`` block of a page is run, so that the site shows
what the code really does. An error in one of them stops the build.
"""

from __future__ import annotations

import ast
import colorsys
import contextlib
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
from unittest import mock

import matplotlib
import pypdfium2
from PIL import Image, ImageChops

import tabular_report as tr

matplotlib.use("Agg")  # Plots need no window.

ROOT = Path(__file__).parents[1]
DOCS, SITE = ROOT / "docs", ROOT / "site"
OUT = SITE / "pages"
PAGES = 3
"""How many pages are shown where a page is the point."""
LONG = 40
"""A table with more rows is shown in part, with a button for the rest."""

EXAMPLES = {
    "Subjects": "demographics disposition populations enrolment medical-history "
    "medications deviations exposure",
    "Adverse events": "ae-overview ae-soc-pt ae-severity ae-events "
    "ae-exposure-adjusted ae-subgroup deaths",
    "Laboratory, vital signs and ECG": "lab-shift lab-grade lab-marked vital-signs "
    "change-from-baseline ecg coloured-cells",
    "Efficacy and pharmacokinetics": "response time-to-event estimates pk-parameters",
    "Listings": "listing listing-pages column-pages",
    "Page and layout": "spanning-headers spanning-headers-2 footnotes-symbols "
    "fonts-borders header-line page-header page-by wide-table no-data",
    "Figures": "figure several-outputs",
    "A table from great_tables": "timetable",
}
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


def card(pdf: bytes, file: Path) -> None:
    """The top of the table, always in the same shape."""
    page = pypdfium2.PdfDocument(pdf)[0].render(scale=2.2).to_pil().convert("RGB")
    page = page.crop(_used(page))
    # Without notes that stand far below the table.
    low = empty = 0
    while low < page.height and empty < 90:
        line = page.crop((0, low, page.width, low + 1)).convert("L").getextrema()
        empty = empty + 1 if line[0] > 250 else 0
        low += 1
    page = page.crop((0, 0, page.width, low))
    page = page.crop(_used(page))
    width = max(page.width, 760)
    shape = Image.new("RGB", (width, width // 2), "white")
    shape.paste(page, ((width - page.width) // 2, 0))
    shape.resize((720, 360), Image.Resampling.LANCZOS).save(file, optimize=True)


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


def example(name: str) -> tuple[str, str, str, Made]:
    """Run one file, and write its page. Gives title, first words, warnings, HTML."""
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
    card((into / f"{name}.pdf").read_bytes(), into / f"{name}-card.png")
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
    return title, _first(words), "; ".join(told), made


def _plain(text: str) -> str:
    """Text of a program, as it is, in Markdown."""
    return re.sub(r"([\\`*_{}\[\]<>#~^$|])", r"\\\1", text)


def _first(words: str) -> str:
    """The first sentence."""
    text = " ".join(words.split("\n\n")[0].split())
    return re.split(r"(?<=[.?]) (?=[A-Z`])", text)[0]


def gallery(groups: dict[str, str], made: dict[str, tuple]) -> str:
    out = []
    for group, names in groups.items():
        out.append(f'## {group}\n\n<div class="cards">')
        for name in names.split():
            title, first, *_ = made[name]
            first = re.sub(r"`(.*?)`", r"<code>\1</code>", first)
            out.append(
                f'<a class="card" href="{name}.html">'
                f'<img src="{name}-card.png" alt="" loading="lazy">'
                f"<b>{title}</b><span>{first}</span></a>"
            )
        out.append("</div>\n")
    return "\n".join(out)


def menu(groups: dict[str, str]) -> str:
    out = ["  - Examples:\n      - examples/index.md\n"]
    for group, names in groups.items():
        files = ", ".join(f"examples/{name}.md" for name in names.split())
        out.append(f'      - "{group}": [{files}]\n')
    return "".join(out)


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


def signature(name: str) -> str:
    """How a function is called, what it says about itself, and its settings."""
    step = hasattr(tr.Report, name)
    what = getattr(tr.Report, name) if step else getattr(tr, _public(name))
    text, _, args = (inspect.getdoc(what) or "").partition("\nArgs:\n")
    says = dict(re.findall(r"^    (\w+): (.*(?:\n        .*)*)", args, re.M))
    names, rows = [], []
    for key, one in inspect.signature(what).parameters.items():
        if key == "self" or not args:
            continue
        star = {one.VAR_POSITIONAL: "*", one.VAR_KEYWORD: "**"}.get(one.kind, "")
        given = one.kind is one.KEYWORD_ONLY or one.default is not one.empty
        names.append(f"{star}{key}{'=' if given and not star else ''}")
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
        elif one.default not in (one.empty, None) and str(one.default) != _UNSET:
            default = f"`{json.dumps(one.default)}`".replace("`false`", "`False`")
        if default:
            default = f' <span class="default">Default: {default}</span>'
        rows.append(
            f'`{star}{key}` <span class="kind">{kind}</span>{default}\n:   {about}\n'
        )
    if says:
        sys.exit(f"{name}: these settings do not exist: {list(says)}")
    start = "." if step else "tr."
    line = f"{start}{name if step else _public(name)}({', '.join(names or ['report'])})"
    line = textwrap.fill(line, 80, subsequent_indent="    ")
    text = text.replace("::\n", ":\n")
    out = f"```python\n{line}\n```\n\n{text}\n"
    if rows:
        settings = "\n".join(rows)
        out += (
            f'\n## Settings\n\n<div class="settings" markdown>\n\n{settings}\n</div>\n'
        )
    return out


_UNSET = "<not given>"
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
    names = _names(EXAMPLES)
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
    cards = gallery(EXAMPLES, shown)
    file.write_text(file.read_text("utf-8").replace("{{gallery}}", cards), "utf-8")
    lists = menu(EXAMPLES)
    config = (DOCS / "mkdocs.yml").read_text("utf-8").replace("  # lists\n", lists)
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
    word = re.compile(r"(?:<p>)?(MADE-[\w-]+?-END)(?:</p>)?")
    for file in (SITE / "_site").rglob("*.html"):
        text = file.read_text("utf-8")
        new = word.sub(lambda found: left.pop(found[1]), text)
        if new != text:
            file.write_text(new, "utf-8")
    index = SITE / "_site/search.json"
    index.write_text(word.sub("", index.read_text("utf-8")), "utf-8")
    if left:
        sys.exit(f"Not on any page: {list(left)}")


def _names(groups: dict[str, str]) -> list[str]:
    return " ".join(groups.values()).split()


if __name__ == "__main__":
    main()
