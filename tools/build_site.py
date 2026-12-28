"""Build the website: ``python tools/build_site.py``, then open site/_site/index.html.

Every example and every ``python`` block of a page is run, so that the site shows
what the code really does. An error in one of them stops the build.
"""

from __future__ import annotations

import ast
import contextlib
import inspect
import io
import json
import re
import runpy
import shutil
import subprocess
import sys
import textwrap
import warnings
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pypdfium2
from PIL import Image, ImageChops

import tabular_report as tr

ROOT = Path(__file__).parents[1]
DOCS, OUT = ROOT / "docs", ROOT / "site"
PAGES = 2
"""How many pages of a long table are shown."""

EXAMPLES = {
    "Subjects": "demographics disposition populations enrolment medical-history "
    "medications deviations exposure",
    "Adverse events": "ae-overview ae-soc-pt ae-severity ae-events "
    "ae-exposure-adjusted ae-subgroup deaths",
    "Laboratory, vital signs and ECG": "lab-shift lab-grade lab-marked vital-signs "
    "change-from-baseline ecg coloured-cells",
    "Efficacy and pharmacokinetics": "response time-to-event estimates pk-parameters",
    "Listings": "listing",
    "Page and layout": "spanning-headers spanning-headers-2 footnotes-symbols "
    "fonts-borders header-line page-header page-by wide-table no-data",
}
GREAT_TABLES = {
    "Arts and business": "cannes-directors cannes-films pizza-sizes pizza-week",
    "Chemistry and physics": "arrhenius-parameters photolysis-spectra voc-lifetimes "
    "half-lives si-constants solar-zenith-angles stable-isotopes",
    "Computing, earth and engineering": "datasets every-locale gibraltar-week "
    "paris-metro spec-correlations supercar-specs",
    "Finance and medicine": "sp500-calendar sp500-decades cohort-characteristics "
    "lab-results",
    "Countries and people": "most-populous-countries oceania-populations "
    "ontario-municipalities",
}
KINDS = {"pdf": "PDF", "docx": "Word", "rtf": "RTF", "md": "Markdown"}


# ---- pictures ---------------------------------------------------------------


def pictures(pdf: bytes, stem: Path, whole: bool = True) -> tuple[int, int]:
    """Save the first pages as PNG. Gives how many were saved, and how many exist."""
    file = pypdfium2.PdfDocument(pdf)
    count = min(len(file), PAGES)
    for i in range(count):
        page = file[i].render(scale=2.2).to_pil().convert("RGB")
        if whole:
            page.save(f"{stem}-{i + 1}.png", optimize=True)
        else:
            _table(page).save(f"{stem}-{i + 1}.png", optimize=True)
        if i == 0 and whole:
            _card(page).save(f"{stem}-card.png", optimize=True)
    return count, len(file)


def _used(page: Image.Image) -> tuple[int, int, int, int]:
    """The part of a page that is not empty, with a little room around it."""
    blank = Image.new("RGB", page.size, "white")
    left, top, right, low = ImageChops.difference(page, blank).getbbox() or (0, 0, 9, 9)
    return (
        max(0, left - 24),
        max(0, top - 24),
        min(page.width, right + 24),
        min(page.height, low + 24),
    )


def _table(page: Image.Image) -> Image.Image:
    """The page without its empty edges, and without notes far below the table."""
    _, low, _, last = ImageChops.invert(page.convert("L")).getbbox() or (0, 0, 9, 9)
    empty = 0
    while low < last and empty < 90:
        line = page.crop((0, low, page.width, low + 1)).convert("L").getextrema()
        empty = empty + 1 if line[0] > 250 else 0
        low += 1
    low = low if empty else min(page.height, low + 24)
    return page.crop(_used(page.crop((0, 0, page.width, low))))


def _card(page: Image.Image) -> Image.Image:
    """The top of the table, always in the same shape."""
    table = _table(page)
    width = max(table.width, 760)
    shape = Image.new("RGB", (width, width // 2), "white")
    shape.paste(table, ((width - table.width) // 2, 0))
    return shape.resize((720, 360), Image.Resampling.LANCZOS)


def shown(name: str, count: int, total: int, about: str) -> str:
    out = []
    for i in range(1, count + 1):
        says = f"Page {i} of {total}" if total > 1 else ""
        alt = f"{about}, page {i}".replace('"', "'")
        out.append(f'![{says}]({name}-{i}.png){{.page fig-alt="{alt}"}}\n')
    return "\n".join(out)


# ---- examples ---------------------------------------------------------------


def example(job: tuple[str, str]) -> tuple[str, str, str]:
    """Run one file, and write its page. Gives its title, first words and warnings."""
    folder, name = job
    source = DOCS / folder / f"{name}.py"
    code = source.read_text("utf-8")
    title, _, words = (ast.get_docstring(ast.parse(code)) or "").partition("\n\n")
    code = code.split('"""', 2)[2].strip()
    into = OUT / folder
    with contextlib.chdir(into), warnings.catch_warnings(record=True) as seen:
        warnings.simplefilter("always")
        runpy.run_path(str(source), run_name=name)
    told = [str(w.message) for w in seen if w.category is tr.TabularReportWarning]
    count, total = pictures((into / f"{name}.pdf").read_bytes(), into / name)
    shutil.copy(source, into)
    files = " ".join(
        f"[{label}]({name}.{kind}){{.file}}"
        for kind, label in {**KINDS, "py": "Python"}.items()
    )
    parts = [_head(title), words, shown(name, count, total, title)]
    parts.append(f"::: {{.files}}\nThe same table as {files}\n:::")
    if told:
        lines = "\n".join(f"- {_plain(text)}" for text in dict.fromkeys(told))
        parts.append(f"## What the package warns about\n\n{lines}")
    parts.append(
        f"## The code\n\n```python\n{code}\n```\n".replace("  # fmt: skip", "")
    )
    if folder == "great_tables":
        parts.append(
            f"The table was made by the authors of `great_tables`, and is in "
            f"[their gallery]({GALLERY}). Only the line with `tr.Report()` is new. "
            f"[MIT licence](LICENSE.txt)."
        )
    (into / f"{name}.qmd").write_text("\n\n".join(parts), "utf-8")
    return title, _first(words), "; ".join(told)


GALLERY = "https://posit-dev.github.io/great-tables/examples/"


def _head(title: str, **more: object) -> str:
    said = {"title": title, **more}
    lines = (f"{key}: {json.dumps(v, ensure_ascii=False)}" for key, v in said.items())
    return "---\n" + "\n".join(lines) + "\n---"


def _plain(text: str) -> str:
    """Text of a program, as it is, in Markdown."""
    return re.sub(r"([\\`*_{}\[\]<>#~^$|])", r"\\\1", text)


def _first(words: str) -> str:
    """The first sentence."""
    text = " ".join(words.split("\n\n")[0].split())
    return re.split(r"(?<=[.?]) (?=[A-Z`])", text)[0]


def gallery(folder: str, groups: dict[str, str], made: dict[str, tuple]) -> str:
    out = []
    for group, names in groups.items():
        out.append(f"## {group}\n\n::: {{.cards}}")
        for name in names.split():
            title, first, _ = made[name]
            out.append(
                f"::: {{.card-link}}\n[![]({folder}/{name}-card.png){{.shot "
                f'fig-alt=""}}\n[{title}]{{.name}}\n[{first}]{{.about}}]'
                f"({folder}/{name}.qmd)\n:::"
            )
        out.append(":::\n")
    return "\n\n".join(out)


def sidebar(folder: str, groups: dict[str, str]) -> str:
    out = [f"    - id: {folder}\n      contents:\n        - {folder}.qmd\n"]
    for group, names in groups.items():
        files = ", ".join(f"{folder}/{name}.qmd" for name in names.split())
        out.append(f'        - section: "{group}"\n          contents: [{files}]\n')
    return "".join(out)


# ---- pages with code --------------------------------------------------------

_BLOCK = re.compile(r"^```(?:python|\{\.python ([^}]*)\})\n(.*?)^```\n", re.M | re.S)


def page(path: Path) -> str:
    """Run the blocks of one page in order, and put what they make below them.

    ``.whole`` shows the whole page and not only the table, ``.screen`` what a
    notebook shows, and ``.skip`` is not run.
    """
    text = (DOCS / path).read_text("utf-8")
    into = OUT / path.parent
    said: dict[str, object] = {"__name__": path.stem}
    number = 0

    def run(found: re.Match[str]) -> str:
        nonlocal number
        marks, code = found[1] or "", found[2]
        block = f"```python\n{code}```\n"
        if ".skip" in marks:
            return block
        number += 1
        value, printed = _run(code, said, f"{path}, block {number}")
        if printed:
            block += f"\n```{{.text .printed}}\n{printed}```\n"
        if isinstance(value, tr.Report):
            if ".screen" in marks:
                view = f"```{{=html}}\n{value._repr_html_()}\n```"
                return f"{block}\n::: {{.screen}}\n{view}\n:::\n"
            pdf = io.BytesIO()
            value.save(pdf, format="pdf")
            stem = f"{path.stem}-{number}"
            whole = ".whole" in marks
            count, total = pictures(pdf.getvalue(), into / stem, whole)
            block += "\n" + shown(stem, count, total, "The table this code makes")
        return block

    with contextlib.chdir(into), warnings.catch_warnings():
        warnings.simplefilter("error")
        text = _BLOCK.sub(run, text)
    if "{{signature}}" in text:
        text = text.replace("{{signature}}", signature(path.stem))
    (OUT / path).write_text(text, "utf-8")
    return str(path)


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
    (r"Mapping\[[^|]*\]", "dictionary"),
    (r"Sequence\[.*?\]\]?", "list"),
    (r"Callable\[.*\]", "function"),
    (r"os\.PathLike\[str\]", "path"),
    (r"IO\[bytes\]", "open file"),
    (r"\bstr\b", "text"),
    (r"\bfloat\b", "number"),
    (r"\bint\b", "whole number"),
    (r"\bbool\b", "True or False"),
    (r"\bAny\b", "see the text"),
    (r" \| ", ", "),
)


def signature(name: str) -> str:
    """How a function is called, what it says about itself, and its settings."""
    step = hasattr(tr.Report, name)
    what = getattr(tr.Report, name) if step else getattr(tr, _public(name))
    call = inspect.signature(what)
    names, rows = [], []
    for key, one in call.parameters.items():
        if key == "self":
            continue
        star = {one.VAR_POSITIONAL: "*", one.VAR_KEYWORD: "**"}.get(one.kind, "")
        given = one.kind is one.KEYWORD_ONLY or one.default is not one.empty
        names.append(f"{star}{key}{'=' if given and not star else ''}")
        kind = str(one.annotation)
        for pattern, plain in _WORDS:
            kind = re.sub(pattern, plain, kind)
        rows.append(f"| `{names[-1]}` | {kind} |")
    start = "." if step else "tr."
    line = f"{start}{name if step else _public(name)}({', '.join(names)})"
    line = textwrap.fill(line, 80, subsequent_indent="    ")
    text = (inspect.getdoc(what) or "").replace("::\n", ":\n")
    table = "\n".join(["| Setting | Takes |", "|---|---|", *rows])
    table += '\n\n: {.settings tbl-colwidths="[30,70]"}'
    return f"```python\n{line}\n```\n\n{text}\n\n{table}\n"


def _public(name: str) -> str:
    return "Report" if name == "report" else name


# ---- everything -------------------------------------------------------------


def main() -> None:
    shutil.rmtree(OUT, ignore_errors=True)
    shutil.copytree(DOCS, OUT, ignore=shutil.ignore_patterns("*.py", "LICENSE"))
    for folder in ("examples", "great_tables"):
        (OUT / folder).mkdir(exist_ok=True)
    shutil.copy(DOCS / "great_tables/LICENSE", OUT / "great_tables/LICENSE.txt")
    sets = {"examples": EXAMPLES, "great_tables": GREAT_TABLES}
    jobs = [(f, n) for f, groups in sets.items() for n in _names(groups)]
    for folder, groups in sets.items():
        files = {path.stem for path in (DOCS / folder).glob("*.py")}
        if files != set(_names(groups)):
            sys.exit(f"Not in a group of {folder}: {files ^ set(_names(groups))}")
    pages = [path.relative_to(DOCS) for path in DOCS.rglob("*.qmd")]
    with ProcessPoolExecutor(6) as pool:
        done = pool.map(page, pages)
        made = dict(zip(jobs, pool.map(example, jobs), strict=True))
        list(done)
    for (folder, name), (_, _, told) in made.items():
        if told:
            print(f"{folder}/{name}: {told}")
    for folder, groups in sets.items():
        file = OUT / f"{folder}.qmd"
        cards = gallery(
            folder, groups, {n: v for (f, n), v in made.items() if f == folder}
        )
        file.write_text(file.read_text("utf-8").replace("{{gallery}}", cards), "utf-8")
    config = OUT / "_quarto.yml"
    lists = "".join(sidebar(folder, groups) for folder, groups in sets.items())
    config.write_text(
        config.read_text("utf-8").replace("    # lists\n", lists), "utf-8"
    )
    subprocess.run(["quarto", "render", str(OUT), "--quiet"], check=True)
    print(f"Open {OUT / '_site/index.html'}")


def _names(groups: dict[str, str]) -> list[str]:
    return " ".join(groups.values()).split()


if __name__ == "__main__":
    main()
