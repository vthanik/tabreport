"""Write a report to files, and its printed values beside them."""

from __future__ import annotations

import errno
import io
import os
import re
from collections.abc import Callable, Mapping, Sequence
from contextlib import suppress
from dataclasses import dataclass, replace
from itertools import chain
from pathlib import Path
from typing import IO, Any
from uuid import uuid4

from . import _values
from ._bands import one_time
from ._conditions import nearest
from ._errors import InputError, ReportError, TablesError, each, once, warn
from ._model import Table
from ._ready import Ready
from ._words import check_name

File = str | os.PathLike[str] | IO[bytes]
ENDINGS = (".docx", ".pdf", ".rtf", ".xlsx", ".html", ".md", ".tex", ".png")


@dataclass(frozen=True, slots=True)
class _Job:
    """One file, and what is written into it."""

    target: Path | IO[bytes]
    kind: str
    reports: Sequence[Ready]
    values: tuple[tuple[str, str], ...] = ()
    """The page columns and values of its name: ``("SEX", "F")``."""


def save(
    reports: Sequence[Ready],
    files: Sequence[File],
    data: bool | str | os.PathLike[str],
    dpi: float | None,
    format: str | None,
) -> None:
    with once(), one_time():
        _save(reports, files, data, dpi, format)


def _save(
    reports: Sequence[Ready],
    files: Sequence[File],
    data: bool | str | os.PathLike[str],
    dpi: float | None,
    format: str | None,
) -> None:
    if not files:
        raise InputError("save() needs the name of a file, such as 'table.docx'.")
    if dpi is not None:
        reports = [_in_dots(one, dpi) for one in reports]
    jobs = [job for file in files for job in _jobs(file, format, reports)]
    _check_names([job.target for job in jobs])
    plans = _beside(data, jobs, reports)
    made: dict[Any, Any] = {}
    try:
        beside = _values_of(plans)
        done = [(job.target, _made(job, made, dpi)) for job in jobs]
    except Exception as error:
        named = {
            one.name: [x for x in reports if x.name == one.name] for one in reports
        }
        if "" not in named and (failed := failing(named, files, format)):
            raise TablesError(failed, named, saving=True) from error
        raise
    _check_names([target for target, _ in (*done, *beside)])
    _write([*done, *beside])


def failing(
    named: Mapping[str, Sequence[Ready]], files: Sequence[File], format: str | None
) -> dict[str, Exception]:
    """The tables that cannot be made for these files."""
    names = [Path(one).suffix for one in files if isinstance(one, str | os.PathLike)]
    endings = [f".{format}"] if format else dict.fromkeys(map(str.lower, names))
    kinds = [ending[1:] for ending in endings if ending in ENDINGS]

    def make(some: Sequence[Ready]) -> None:
        for kind in kinds:
            _content(_Job(Path(), kind, some), {}, None)

    return each(named, make)[1]


def _in_dots(one: Ready, dpi: float) -> Ready:
    """With this many dots per inch for its figures."""
    figure = one.figure and replace(one.figure, dpi=dpi)
    parts = tuple(tuple(_in_dots(part, dpi) for part in row) for row in one.parts)
    return replace(one, figure=figure, parts=parts)


# ---- which files ------------------------------------------------------------

_FIELD = re.compile(r"\{([^{}]*)\}")


def _jobs(file: File, format: str | None, reports: Sequence[Ready]) -> list[_Job]:
    """One file, or one for each value of the page columns in its name."""
    if format is not None and not isinstance(format, str):
        raise InputError(f"save(): format={format!r} is not text such as 'pdf'.")
    if not isinstance(file, str | os.PathLike):
        if isinstance(file, io.TextIOBase):
            raise InputError(
                "save() writes bytes, and this target takes text. Use io.BytesIO() or "
                "open(name, 'wb')."
            )
        if format is None:
            raise InputError("To write to memory, name the format: format='pdf'.")
        return [_Job(file, _kind("." + format), reports)]
    path = Path(file).expanduser()
    folder(path)
    kind = _kind("." + format if format else path.suffix)
    ending = path.suffix.lower()
    if ending in ENDINGS and ending != f".{kind}":
        raise InputError(
            f"save(): the name {path.name!r} says {ending[1:]}, and format={format!r} "
            "says something else. Leave out format=, or change the name."
        )
    return _for_each_value(path, kind, reports)


def _for_each_value(path: Path, kind: str, reports: Sequence[Ready]) -> list[_Job]:
    names = list(dict.fromkeys(_FIELD.findall(path.name)))
    if not names:
        return [_Job(path, kind, reports)]
    out: dict[str, _Job] = {}
    for values in _page_values(names, reports):
        said = {f"{{{name}}}": _in_name(value) for name, value in values}
        new = _FIELD.sub(lambda m: said[m[0]], path.name)  # noqa: B023
        if new.lower() in out:
            both = [dict(out[new.lower()].values), dict(values)]
            raise InputError(
                f"save(): {both[0]!r} and {both[1]!r} both give the file {new!r}. "
                "Change one of the values."
            )
        some = [has for one in reports if (has := _only(one, dict(values)))]
        out[new.lower()] = _Job(path.with_name(new), kind, some, values)
    return list(out.values())


def _only(one: Ready, values: dict[str, str]) -> Ready | None:
    """The pages with these values. ``{name}`` is the name in the dictionary."""
    if one.name and values.pop("name", one.name) != one.name:
        return None
    some = one.only(values) if values else one
    return some if some.says.leaves else None


def _page_values(
    names: Sequence[str], reports: Sequence[Ready]
) -> list[tuple[tuple[str, str], ...]]:
    """Each value of these page columns, in the order of the pages."""
    out: dict[tuple[tuple[str, str], ...], None] = {}
    for one in reports:
        called = {"name": one.name} if one.name else {}
        for leaf in one.says.leaves:
            known = {**leaf.values, **called}
            for name in names:
                if name in known:
                    continue
                if name == "name":
                    raise InputError(
                        "save(): {name} is the name of a table in a dictionary. Write "
                        'tr.Report({"t_14_1_1": table, "t_14_3_1": other}).'
                    )
                if leaf.values:
                    hint = nearest(name, list(known))
                elif one.told:  # the user of tabsummary has no data to give here
                    hint = f"Write pages={name!r} in table(), where the table is made."
                elif one.figure is not None and one.figure.source is not None:
                    hint = f"Write pages={name!r} where the figure is made."
                else:
                    hint = f"Write tr.Report(data, pages={name!r})."
                this = f"the table {one.name!r}" if one.name else "this report"
                raise InputError(
                    f"save(): {{{name}}} in the name of a file is a column of pages=, "
                    f"and {this} has no pages of it. {hint}"
                )
            out[tuple((name, known[name]) for name in names)] = None
    return list(out)


def _check_names(targets: Sequence[Path | IO[bytes]]) -> None:
    """Stop at a name that Windows refuses, and at two names of one file."""
    seen: dict[str, Path] = {}
    for one in targets:
        if not isinstance(one, Path):
            continue
        check_name(one.name, "save()")
        other = seen.setdefault(str(one.resolve()).lower(), one)
        if other is not one:
            raise InputError(
                f"save(): the same file is named twice: {str(other)!r} and "
                f"{str(one)!r}. Change one of the names. Capital letters do not count."
            )


def _in_name(value: str) -> str:
    """A value without the signs that no file name can have."""
    return re.sub(r'[\\/:*?"<>|\s]+', "_", value.strip()) or "_"


def _kind(ending: str) -> str:
    ending = ending.lower()
    if ending not in ENDINGS:
        known = ", ".join(ENDINGS[:-1])
        raise InputError(
            f"save() does not know the ending {ending!r}. Use {known} or {ENDINGS[-1]}."
        )
    return ending[1:]


def folder(path: Path) -> Path:
    if not path.parent.is_dir():
        raise InputError(f"The folder {str(path.parent)!r} does not exist.")
    return path


# ---- what is in them --------------------------------------------------------


def _made(job: _Job, made: dict[Any, Any], dpi: float | None) -> bytes:
    """The content of a file. The same content is made only once."""
    key = (job.kind, job.values)
    if key not in made:
        made[key] = _content(job, made, dpi)
    out: bytes = made[key]
    return out


def _content(job: _Job, made: dict[Any, Any], dpi: float | None) -> bytes:
    reports, kind = job.reports, job.kind
    if kind == "html":
        from ._formats.html import render

        return render([t for one in reports for t in one.whole()])
    if kind == "md":
        from ._formats.md import render

        # Numbers are lined up by counting signs, not by a font.
        wide = [one.all_wide() for one in reports]
        return render([t for one in wide for t in one.whole(fitted=False)])
    if kind == "png":
        from ._formats.png import render as picture

        return picture([t for one in reports for t in one.picture()], dpi or 300)
    if kind == "xlsx":
        return _workbook(reports)
    if kind == "tex":
        return _latex(reports)
    if kind == "rtf" and any(
        part.styled or part.other_fonts for one in reports for part in one.every
    ):
        basic = [one.with_basic_fonts() for one in reports]
        return _on_pages("rtf")([t for one in basic for t in one.pages()])
    if kind == "docx":
        _only_named(reports)
    key = ("pages", job.values)
    if key not in made:
        made[key] = [t for one in reports for t in _pages(one, made)]
    return _on_pages(kind)(made[key])


def _pages(one: Ready, made: dict[Any, Any]) -> list[Table]:
    """Laid out once, also for a file of its own and a file with all tables."""
    if id(one) not in made:
        made[id(one)] = one.pages()
    out: list[Table] = made[id(one)]
    return out


def _latex(reports: Sequence[Ready]) -> bytes:
    from ._formats.tex import SIGNS, render
    from ._to_gt import Signs, apart, convert

    if any(one.data is None for one in reports):
        raise InputError(
            "save(): a .tex file holds tables of a data frame, one below the other. "
            "Save a figure as .pdf, and write \\includegraphics{figure.pdf} "
            "in the article."
        )
    pages = [page for one in reports for page in apart(one)]
    return render([convert(one, (), Signs(*SIGNS)) for one in pages])


def _on_pages(kind: str) -> Callable[[Sequence[Table]], bytes]:
    # Loaded here, because ReportLab is only needed for PDF.
    if kind == "rtf":
        from ._formats.rtf import render
    elif kind == "docx":
        from ._formats.docx import render
    else:
        from ._formats.pdf import render
    return render


def _workbook(reports: Sequence[Ready]) -> bytes:
    from ._formats.xlsx import render

    return render([table for one in reports for table in one.sheets()])


def _only_named(reports: Sequence[Ready]) -> None:
    """Say it if a reader of a Word file may not see the chosen font."""
    fonts = dict.fromkeys(chain(*(one.other_fonts for one in reports)))
    for font in fonts:
        warn(
            f"A Word file only names the font {font!r}. A computer without it "
            "shows another one. A PDF holds the font itself."
        )


# ---- the printed values -----------------------------------------------------

_Plan = tuple[Path, Sequence[Ready]]
"""A file for printed values, and the reports that they come from."""


def _beside(data: Any, jobs: Sequence[_Job], every: Sequence[Ready]) -> list[_Plan]:
    """The files for the printed values. Nothing is made yet, only checked."""
    if data is False:
        return []
    if data is not True:
        if not isinstance(data, str | os.PathLike):
            raise InputError("save(): data= is True, False or the name of a file.")
        path = folder(Path(data).expanduser())
        if path.suffix[1:].lower() not in _values.KINDS:
            raise InputError(
                f"save(): data= does not know the ending {path.suffix!r}. Use .csv, "
                ".parquet or .json."
            )
        if not _FIELD.search(path.name):
            return [(path, _all(jobs))]
        some = _for_each_value(path, "", every)
        return [(Path(str(one.target)), one.reports) for one in some]
    named = [(job.target, job) for job in jobs if isinstance(job.target, Path)]
    if not named:
        raise InputError(
            "save(): data=True puts the data beside a file, and only files in "
            "memory are named. Give it a name: data='table.csv'."
        )
    out: dict[tuple[str, Any], _Plan] = {}
    for path, job in named:
        # A name such as "t_14.1" with format= has no ending.
        stem = path.stem if path.suffix.lower() in ENDINGS else path.name
        beside = path.with_name(f"{stem}.csv")
        out.setdefault((str(beside).lower(), job.values), (beside, job.reports))
    return list(out.values())


def _values_of(plans: Sequence[_Plan]) -> list[tuple[Path, bytes]]:
    """The files with their content. What would be written twice is there once."""
    out: dict[tuple[str, bytes], tuple[Path, bytes]] = {}
    for plan in plans:
        for path, content in _checked_values(*plan):
            out.setdefault((str(path).lower(), content), (path, content))
    return list(out.values())


def _all(jobs: Sequence[_Job]) -> list[Ready]:
    """The reports of all files that differ in what they hold."""
    different = {job.values: job.reports for job in jobs}
    return list(different.get((), chain(*different.values())))


def _checked_values(path: Path, reports: Sequence[Ready]) -> list[tuple[Path, bytes]]:
    """The values of each table: ``t.csv``, or ``t-1.csv``, ``t-2.csv`` for several.

    In a page with several parts, their place in the page follows: ``t-2-1.csv``.
    """
    kind = path.suffix[1:].lower()
    tables: list[tuple[str, Ready]] = []
    names = [one.name for one in reports]
    for i, one in enumerate(reports, 1):
        called = one.name if names.count(one.name) == 1 else ""
        place = f"-{called or i}" if len(reports) > 1 else ""
        inside = enumerate(chain(*one.parts), 1)
        tables += [(f"{place}-{n}", part) for n, part in inside] or [(place, one)]
    found = [
        (place, one)
        for place, one in tables
        if one.figure is None or one.figure.frame is not None
    ]
    out = []
    for place, one in found or tables[:1]:
        out.append(
            (path.with_stem(path.stem + place), _values.written(one.frame, kind))
        )
        if one.numbers is not None:
            name = path.with_stem(f"{path.stem}{place}-numbers")
            out.append((name, _values.written(one.all_numbers, kind)))
    return out


# ---- the disk ---------------------------------------------------------------


def _write(files: Sequence[tuple[Path | IO[bytes], bytes]]) -> None:
    """Write all files or none: each one beside its place, then all are swapped in."""
    name = f".tr-{uuid4().hex[:12]}"
    places = {
        one: (one.with_name(f"{name}-{i}"), one.with_name(f"{name}-{i}-old"))
        for i, (one, _) in enumerate(files)
        if isinstance(one, Path)
    }
    """For each file, its new content and then its old one, until all is done."""
    new = {one for one in places if not os.path.lexists(one)}
    kept: list[str] = []
    now: Path | IO[bytes] = Path()
    try:
        for now, content in files:
            if isinstance(now, Path):
                _spare(now, places[now][0], content)
        for now, (spare, old) in places.items():
            if now not in new:
                os.replace(now, old)
            os.replace(spare, now)
        for now, content in files:
            if not isinstance(now, Path):
                now.write(content)
    except BaseException as error:  # Also an interrupt.
        kept = _put_back(places, new)
        more = f"Not put back: {', '.join(kept)}." if kept else "No file was changed."
        if isinstance(error, OSError) and isinstance(now, Path):
            raise ReportError(
                f"Not saved: {now} ({error.strerror or error}). Is the file open in "
                f"another program? {more}"
            ) from error
        error.add_note(more)
        raise
    finally:
        for spare, old in places.values():
            for one in (spare,) if kept else (spare, old):
                with suppress(OSError):
                    one.unlink(missing_ok=True)


def _spare(target: Path, spare: Path, content: bytes) -> None:
    """Write the new content beside ``target``, with the rights of the old file."""
    if target.is_dir():
        raise IsADirectoryError(errno.EISDIR, os.strerror(errno.EISDIR))
    with spare.open("xb") as out:
        if target.exists():
            spare.chmod(target.stat().st_mode & 0o777)
        out.write(content)


def _put_back(places: Mapping[Path, tuple[Path, Path]], new: set[Path]) -> list[str]:
    """Put the old files back, and say which ones cannot be.

    The disk says what was done, because an interrupt can come at any moment.
    """
    kept = []
    for target, (spare, old) in places.items():
        try:
            if os.path.lexists(old):
                os.replace(old, target)
            elif target in new and not spare.exists():
                target.unlink(missing_ok=True)
        except OSError:
            kept.append(f"{target}" + f" (the old file is {old})" * old.exists())
    return kept
