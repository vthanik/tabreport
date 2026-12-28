"""``Report``: the data, the steps, and ``save``."""

from __future__ import annotations

import os
import tempfile
from collections.abc import Callable, Mapping, Sequence
from dataclasses import replace
from pathlib import Path
from typing import IO, Any, Final, Literal

from ._colors import as_hex
from ._errors import InputError, NotAvailableYet, TabularReportError
from ._frame import Frame
from ._measure import FAMILIES, family
from ._model import Table
from ._resolve import COLUMN_ONLY, Settings, Style, resolve


class _NotSaid:
    def __repr__(self) -> str:
        return "<not given>"


_NOT_SAID: Final[Any] = _NotSaid()
_LATER = {".html": "HTML", ".md": "Markdown"}


class Report:
    """Lay out a data frame on pages.

    ``data`` is a pandas, Polars or other data frame with one row for each row of
    the table. ``columns`` picks the columns, their order and their labels:
    ``{"name in the data": "Label"}``, or a list of names. Without it every column
    is shown.

    Every step returns a new report, so steps can be chained::

        (
            tr.Report(sales, columns={"product": "Product", "units": "Units"})
            .title("Sales by product")
            .save("sales.pdf", "sales.docx")
        )
    """

    __slots__ = ("_data", "_says")

    def __init__(
        self,
        data: Any,
        columns: Mapping[str, str] | Sequence[str] | None = None,
    ) -> None:
        if type(data).__module__.split(".")[0] == "great_tables":
            raise NotAvailableYet("great_tables tables are not available yet.")
        self._data = Frame(data)
        if columns is None:
            labels = {name: name for name in self._data.names}
        elif isinstance(columns, Mapping):
            labels = dict(columns)
        elif isinstance(columns, str):
            raise InputError(f"columns= needs a list: columns=[{columns!r}].")
        else:
            labels = {name: name for name in columns}
            if len(labels) != len(columns):
                raise InputError("columns= names a column twice.")
        if not labels:
            raise InputError("columns= is empty, so there is nothing to print.")
        for name, label in labels.items():
            self._data.check(name, "columns=")
            if not isinstance(label, str):
                raise InputError(f"The label of column {name!r} must be text.")
        self._says = Settings(columns=tuple(labels.items()))

    def _with(self, **changes: Any) -> Report:
        new = object.__new__(type(self))
        new._data = self._data
        new._says = replace(self._says, **changes)
        return new

    def __repr__(self) -> str:
        shown = [name for name, _ in self._says.columns]
        used = {*shown, self._says.group}
        lines = [f"<Report: {self._data.height} rows, {len(shown)} columns>"]
        lines += [f"  {t}" for t in self._says.titles]
        lines.append(f"  shown: {', '.join(shown)}")
        if hidden := [n for n in self._data.names if n not in used]:
            lines.append(f"  not shown: {', '.join(hidden)}")
        return "\n".join(lines)

    # ---- steps --------------------------------------------------------------

    def title(self, *lines: str) -> Report:
        """The title lines above the table. A second call replaces the first."""
        return self._with(titles=_lines(lines, "title()"))

    def footnote(
        self,
        *lines: str,
        rows: Any = None,
        columns: Any = None,
        spanner: str | None = None,
        part: str | None = None,
    ) -> Report:
        """Lines under the table. Every call adds lines."""
        if any(x is not None for x in (rows, columns, spanner, part)):
            raise NotAvailableYet("Notes with a mark are not available yet.")
        return self._with(notes=(*self._says.notes, *_lines(lines, "footnote()")))

    def big_n(self, counts: Mapping[str, Any], text: str | None = None) -> Report:
        """The number of subjects under a column label, such as ``N=86``.

        ``counts`` is ``{"placebo": 86, ...}``. ``text`` is what is printed, with
        ``{n}`` for the number. A second call changes only what it names.
        """
        shown = [name for name, _ in self._says.columns]
        for name in counts:
            self._data.check(name, "big_n()")
            if name not in shown:
                raise InputError(f"big_n(): column {name!r} is not shown.")
        if text is not None and "{n}" not in text:
            raise InputError("big_n(): text= must hold {n}, as in 'N={n}'.")
        return self._with(
            big_n={**self._says.big_n, **counts},
            big_n_text=text or self._says.big_n_text,
        )

    def groups(
        self,
        *columns: str,
        display: Literal["row", "column"] = "row",
        blank_line: bool = True,
    ) -> Report:
        """Put a heading above each group of rows with the same value.

        The rows must already be in order. ``blank_line`` puts an empty line
        between two groups.
        """
        if not columns:
            raise InputError("groups() needs the name of a column.")
        for name in columns:
            self._data.check(name, "groups()")
        if len(columns) > 1 or display != "row":
            raise NotAvailableYet(
                "Several group columns and display='column' are not available yet."
            )
        if [name for name, _ in self._says.columns] == [columns[0]]:
            raise InputError("groups(): no other column is left to print.")
        return self._with(group=columns[0], blank_line=blank_line)

    def style(
        self,
        *,
        rows: Any = None,
        columns: str | Sequence[str] | None = None,
        cells: Any = None,
        spanner: str | None = None,
        part: str | None = None,
        bold: bool | None = _NOT_SAID,
        italic: bool | None = _NOT_SAID,
        underline: bool | None = _NOT_SAID,
        color: str | None = _NOT_SAID,
        background: str | None = _NOT_SAID,
        align: Literal["left", "center", "right", "decimal"] | None = _NOT_SAID,
        width: float | str | None = _NOT_SAID,
        indent_by: str | None = _NOT_SAID,
        format: str | Callable[[Any], Any] | None = _NOT_SAID,
        missing: str | None = _NOT_SAID,
    ) -> Report:
        """How cells look. The later of two styles wins.

        ``rows`` is ``{"column": value}``, a condition such as
        ``pl.col("n") > 10``, or a function that gets the data frame. ``columns``
        is one name or a list. ``cells`` marks cells by their own values, in many
        columns at once: ``cells=cs.numeric() < 0``. Without a place, the style is
        for every cell of the body.

        ``width`` (inches, or ``"40%"`` of the page), ``indent_by`` (a column with
        the level of each row), ``format`` (a number format or a function) and
        ``missing`` (text for a missing value) are for whole columns.
        """
        if spanner is not None or part is not None:
            raise NotAvailableYet("Styles for headers are not available yet.")
        said = {
            "bold": bold,
            "italic": italic,
            "underline": underline,
            "color": color,
            "background": background,
            "align": align,
            "width": width,
            "indent_by": indent_by,
            "format": format,
            "missing": missing,
        }
        said = {k: v for k, v in said.items() if v is not _NOT_SAID}
        if not said:
            raise InputError("style() needs a setting, such as bold=True.")
        self._check_style(said)
        whole = [k for k in COLUMN_ONLY if k in said]
        if whole and (rows is not None or cells is not None):
            place = "rows=" if rows is not None else "cells="
            raise InputError(
                f"style(): {whole[0]}= is for whole columns, so it cannot be used "
                f"with {place}."
            )
        if cells is not None:
            if rows is not None or columns is not None:
                raise InputError(
                    "style(): cells= is used alone. To mark one column by the values "
                    "of another, use rows= with columns=."
                )
            one = Style(said, cells=self._data.cells(cells))
        else:
            names = (columns,) if isinstance(columns, str) else columns
            if names is not None:
                names = tuple(self._data.check(n, "style()") for n in names)
            one = Style(
                said,
                columns=names,
                rows=None if rows is None else self._data.rows(rows),
            )
        return self._with(styles=(*self._says.styles, one))

    def _check_style(self, said: dict[str, Any]) -> None:
        for name in ("color", "background"):
            if said.get(name) is not None:
                said[name] = as_hex(said[name])
        for name in ("bold", "italic", "underline"):
            if not isinstance(said.get(name), bool | None):
                raise InputError(f"style(): {name}= must be True, False or None.")
        sides = ("left", "center", "right", "decimal", None)
        if said.get("align") not in sides:
            raise InputError(f"style(): align= must be one of {sides[:-1]}.")
        if (depth := said.get("indent_by")) is not None:
            self._data.check(depth, "style()")
            if depth not in self._data.numeric:
                raise InputError(f"style(): column {depth!r} must hold numbers.")
        width = said.get("width")
        if width is not None:
            text = width[:-1] if isinstance(width, str) and width[-1:] == "%" else width
            try:
                good = float(text) > 0 and isinstance(width, str) == (text is not width)
            except (TypeError, ValueError):
                good = False
            if not good:
                raise InputError("style(): width= is in inches, or such as '40%'.")

    def page(
        self,
        *,
        size: Literal["letter", "a4"] = _NOT_SAID,
        orientation: Literal["landscape", "portrait"] = _NOT_SAID,
        margins: float | Sequence[float] = _NOT_SAID,
        font: str = _NOT_SAID,
        font_size: float = _NOT_SAID,
        **later: Any,
    ) -> Report:
        """The paper and the font. A second call changes only what it names.

        ``margins`` is in inches: one number, or top, right, bottom and left.
        """
        if later:
            raise NotAvailableYet(f"page({next(iter(later))}=) is not available yet.")
        changes: dict[str, Any] = {}
        if size is not _NOT_SAID:
            changes["size"] = _one_of(size, ("letter", "a4"), "size")
        if orientation is not _NOT_SAID:
            sides = ("landscape", "portrait")
            changes["orientation"] = _one_of(orientation, sides, "orientation")
        if margins is not _NOT_SAID:
            four = (
                (margins,) * 4 if isinstance(margins, int | float) else tuple(margins)
            )
            if len(four) != 4 or any(m < 0 for m in four):
                raise InputError("page(): margins= is one number of inches, or four.")
            changes["margins"] = tuple(float(m) for m in four)
        if font is not _NOT_SAID:
            changes["font"] = FAMILIES[family(font)][0]
        if font_size is not _NOT_SAID:
            if not font_size > 0:
                raise InputError("page(): font_size= must be more than 0.")
            changes["font_size"] = float(font_size)
        page = replace(self._says.page, **changes)
        if page.available <= 1:
            raise InputError("page(): these margins leave no room for the table.")
        return self._with(page=page)

    def spanners(self, spanners: Mapping[str, Any]) -> Report:
        """Headings over several columns."""
        raise NotAvailableYet("spanners() is not available yet.")

    def split_by(self, column: str, **settings: Any) -> Report:
        """One section for each value of a column."""
        raise NotAvailableYet("split_by() is not available yet.")

    def pipe(
        self, function: Callable[..., Report], *args: Any, **kwargs: Any
    ) -> Report:
        """Put your own function into the chain: ``.pipe(house_style)``."""
        out = function(self, *args, **kwargs)
        if not isinstance(out, Report):
            name = getattr(function, "__name__", "the function")
            raise InputError(f"pipe(): {name} must return the report.")
        return out

    # ---- files --------------------------------------------------------------

    def save(
        self,
        *files: str | os.PathLike[str] | IO[bytes],
        format: Literal["rtf", "docx", "pdf"] | None = None,
    ) -> Report:
        """Write one or more files. The ending decides the format.

        ``.save(buffer, format="pdf")`` writes to memory. Everything is made before
        the first file is written, so an error leaves no half-finished files.
        """
        if not files:
            raise InputError("save() needs the name of a file, such as 'table.pdf'.")
        targets = [_target(f, format) for f in files]
        paths = [t.resolve() for t, _ in targets if isinstance(t, Path)]
        if len(set(paths)) < len(paths):
            raise InputError("save(): the same file is named twice.")
        table = resolve(self._data, self._says)
        made: dict[str, bytes] = {}
        for _, kind in targets:
            if kind not in made:
                made[kind] = _render(table, kind)
        _write([(target, made[kind]) for target, kind in targets])
        return self


def _one_of(value: Any, allowed: tuple[str, ...], name: str) -> Any:
    if value not in allowed:
        raise InputError(f"page(): {name}= must be one of {allowed}, not {value!r}.")
    return value


def _lines(lines: tuple[Any, ...], where: str) -> tuple[str, ...]:
    for one in lines:
        if not isinstance(one, str):
            kind = type(one).__name__
            raise InputError(f"{where} takes lines of text, not {kind!r}.")
    return lines


def _target(
    file: str | os.PathLike[str] | IO[bytes], format: str | None
) -> tuple[Path | IO[bytes], str]:
    if isinstance(file, str | os.PathLike):
        path = Path(file).expanduser()
        ending = "." + format if format else path.suffix.lower()
        if not path.parent.is_dir():
            raise InputError(f"The folder {str(path.parent)!r} does not exist.")
        target: Path | IO[bytes] = path
    else:
        if format is None:
            raise InputError("To write to memory, name the format: format='pdf'.")
        ending, target = "." + format, file
    if ending in _LATER:
        raise NotAvailableYet(f"{_LATER[ending]} files are not available yet.")
    if ending not in (".rtf", ".docx", ".pdf"):
        raise InputError(
            f"save() does not know the ending {ending!r}. Use .rtf, .docx or .pdf."
        )
    return target, ending[1:]


def _render(table: Table, kind: str) -> bytes:
    # Loaded here, because ReportLab is only needed for PDF.
    if kind == "rtf":
        from ._formats.rtf import render
    elif kind == "docx":
        from ._formats.docx import render
    else:
        from ._formats.pdf import render
    return render(table)


def _write(files: Sequence[tuple[Path | IO[bytes], bytes]]) -> None:
    """Write each file next to its place, then swap it in."""
    saved: list[str] = []
    failed: list[str] = []
    for target, content in files:
        if not isinstance(target, Path):
            target.write(content)
            continue
        spare = None
        try:
            handle, spare = tempfile.mkstemp(dir=target.parent, prefix=".tr-")
            with os.fdopen(handle, "wb") as out:
                out.write(content)
            mode = target.stat().st_mode & 0o777 if target.exists() else _new_mode()
            os.chmod(spare, mode)
            os.replace(spare, target)
            saved.append(str(target))
        except OSError as error:
            failed.append(f"{target} ({error.strerror or error})")
            if spare is not None and os.path.exists(spare):
                os.unlink(spare)
    if failed:
        raise TabularReportError(
            f"Not saved: {', '.join(failed)}. Is the file open in another program? "
            f"Saved: {', '.join(saved) or 'none'}."
        )


def _new_mode() -> int:
    mask = os.umask(0)
    os.umask(mask)
    return 0o666 & ~mask
