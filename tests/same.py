"""Write the files of R and Python in one way, to see only real differences."""

import re

from readers import unmarked

BORDER = r"(?:\\brdr[a-z]+(?:\d+|<[^>]*>)?)+"
ROW_LINE = r"\\trbrdr([lr])(" + BORDER + ")"
PROGRAM = r"(?:\w+\.(?:R|py)|pytest|&lt;interactive&gt;|<interactive>)"
STAMP = PROGRAM + r" \d{2}[A-Z]{3}\d{4} \d\d:\d\d:\d\d"


def brackets(text: str) -> str:
    """What R wrote, with the gaps that line numbers up behind a bracket or a comma.

    R writes "(100  )" where another cell has "(62.5)". Here it is "(100)  ": the gap
    before the bracket looked like a mistake in tables of n (%). So did "0.5 , 0.75".
    """
    return re.sub(r"((?:\\u160\?|\u00a0)+)(%?[)\]]|[,;] )", r"\2\1", unnumbered(text))


def unnumbered(text: str) -> str:
    """Without the number of the output, and with the population as it is called in R.
    Here it has the name of ICH E9."""
    text = text.replace("Full Analysis Set", "ITT Population")
    return re.sub(r"\b(Table|Listing|Figure) \d+(\.\d+)+", r"\1 0", text)


def table_for_each_page(text: str) -> str:
    """R prints the label of a page, and its counts, as lines inside one table.

    Markdown ends a table there, so here each page has a table of its own.
    """
    out: list[str] = []
    head: list[str] = []
    lines = text.split("\n")
    at = 0
    while at < len(lines):
        now, after = lines[at], lines[at + 1 : at + 3]
        if len(after) == 2 and after[0].startswith("| :") and after[1][:2] == "**":
            head = [now, after[0]]
            at += 2
        elif head and now.startswith("**"):
            out += [*([""] if out[-1] else []), now, ""]
            counts = after[0].startswith("|  |")
            cells = zip(_cells(head[0]), _cells(after[0]), strict=True)
            named = ["<br/>".join(filter(None, both)) for both in cells]
            out += [f"| {' | '.join(named)} |" if counts else head[0], head[1]]
            at += 2 if counts else 1
        else:
            out.append(now)
            at += 1
    return "\n".join(out)


def _cells(line: str) -> list[str]:
    return line[2:-2].split(" | ")


def open_ended(text: str) -> str:
    """Without the things in which the files differ on purpose.

    Every page ends with a line; R had only that below the last row. A row in RTF is as
    high as its text; R gives it a least height. The line after a table is 1 pt high.
    In RTF, no row runs over two pages, and Word does not squeeze the spaces of a line.
    The line above the notes has 3 pt below it, and not an empty line.
    A table in Word carries its title as alternative text, marks for a screen reader
    (test_heard.py) and for a list of
    tables.
    """
    text = unmarked(text)
    text = re.sub(r"<w:tbl(Caption|Look) [^>]*/>", "", text)
    thin = r"(?:\\f\d+)?(?:\\sl-1\\slmult0)?\\fs\d+\\par"
    text = re.sub(r"(\\row\n)\\pard\\plain" + thin, r"\1", text)
    exact = r'<w:spacing w:line="20" w:lineRule="exact"/>'
    text = re.sub(rf"<w:p><w:pPr>{exact}</w:pPr></w:p>(?=<w:sectPr>)", "", text)
    text = re.sub(rf"(?<=</w:tbl><w:p><w:pPr>){exact}", "", text)
    text = re.sub(exact.replace("20", "60"), "", text).replace(
        "<w:p><w:pPr></w:pPr></w:p>", "<w:p/>"
    )
    text = text.replace("\\sl-60\\slmult0", "")
    text = re.sub(r"(\\trq[lcr])\\trrh\d+", r"\1", text)
    text = text.replace("\\trkeep", "").replace("\\jexpand", "")
    text = re.sub(r"<w:tblBorders><w:bottom [^>]*/></w:tblBorders>", "", text)
    text = re.sub(r"\\trbrdrb" + BORDER, "", text)
    return text.replace("\\brdrtbl", "\\brdrnone")


def rtf(text: str) -> list[str]:
    """The lines of an RTF file.

    - Colours are named by their value. The order in the colour table is free.
    - The outer lines of a row are on its first and last cell. R writes them on
      the row, where a cell that says "no line" hides them in Word.
    - A side without a line is not said.
    - The side margin of a row counts only for text in a cell without its own.
    """
    text = re.sub(r"(?m)^\\cell$", r"\\pard\\plain\\intbl\\fs20\\cell", text)
    text = open_ended(re.sub(STAMP, "PROGRAM TIME", text))
    table = re.search(r"\{\\colortbl;(.*?)\}\n", text)
    colors = table[1].split(";") if table else []
    text = text.replace(table[0], "") if table else text
    text = re.sub(
        r"\\(cf|clcbpat|cbpat|brdrcf)(\d+)",
        lambda m: f"\\{m[1]}<{colors[int(m[2]) - 1]}>",
        text,
    )
    out: list[str] = []
    outer: dict[str, str] = {}
    cells: list[int] = []
    for line in text.splitlines():
        if line.startswith("\\trowd"):
            outer = dict(re.findall(ROW_LINE, line))
            line = re.sub(ROW_LINE, "", line)
            cells = []
        elif "\\cellx" in line:
            cells.append(len(out))
        elif cells:
            for side, at in (("l", cells[0]), ("r", cells[-1])):
                if side in outer:
                    out[at] = _with_line(out[at], side, outer[side])
            cells = []
        out.append(line)
    return [_ordered(line) for line in _without_gaps(out)]


def _without_gaps(lines: list[str]) -> list[str]:
    row, own, empty = 0, False, False
    for i, line in enumerate(lines):
        if line.startswith("\\trowd"):
            row, own, empty = i, True, True
        elif "\\cellx" in line:
            own &= "\\clpadt" in line and "\\clpadr" in line
        elif line.endswith("\\cell"):
            empty &= not re.sub(r"\\[a-z]+-?\d* ?", "", line)
        elif line == "\\row" and (own or empty):
            lines[row] = re.sub(r"\\trgaph\d+", "", lines[row])
    return lines


def _with_line(cell: str, side: str, line: str) -> str:
    cell = cell.replace(f"\\clbrdr{side}\\brdrnone", "")
    return cell if f"\\clbrdr{side}" in cell else f"\\clbrdr{side}{line}{cell}"


def _ordered(line: str) -> str:
    """The borders of a cell in one order, without those that are not there."""
    if "\\cellx" not in line:
        return line
    border = r"\\clbrdr[tblr]" + BORDER
    if "\\clmrg" in line:
        # A line inside a merged cell is not drawn.
        line = re.sub(r"\\clbrdrl" + BORDER, "", line)
    found = sorted(b for b in re.findall(border, line) if "brdrnone" not in b)
    rest = re.sub(border, "", line)
    merged = "".join(re.findall(r"\\clm(?:gf|rg)", rest))
    return "".join(found) + merged + re.sub(r"\\clm(?:gf|rg)", "", rest)


def word(text: str) -> list[str]:
    """The elements of a part of a Word file, without what says nothing."""
    text = open_ended(re.sub(STAMP, "PROGRAM TIME", text))
    text = text.replace(' w:space="0"', "").replace("<w:rPr></w:rPr>", "")
    text = re.sub(r'<w:szCs w:val="\d+"/>', "", text)  # For Arabic and Hebrew only.
    text = text.replace('w:color="auto"', 'w:color="212529"')
    # The space at the sides of a cell that Word takes by itself.
    text = text.replace(
        '<w:tcMar><w:left w:w="108" w:type="dxa"/><w:right w:w="108" w:type="dxa"/>'
        "</w:tcMar>",
        "",
    )
    return text.replace("><", ">\n<").splitlines()
