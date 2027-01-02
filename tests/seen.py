"""What a report prints, for the tests."""


class Told:
    """An object of another package that says itself how it is printed."""

    def __init__(self, data, **words):
        self.said = {"data": data, **words}

    def __tabreport__(self):
        return self.said


def pages(report):
    """The finished tables of a file, one for each start of a page."""
    return [table for one in report._ready() for table in one.pages()]


def table_of(report):
    return pages(report)[0]


def whole(report):
    """The finished tables of a screen."""
    return [table for one in report._ready() for table in one.whole()]


def texts(report):
    """The text of every body cell, without the spaces that line numbers up."""
    return [
        [c.plain.replace("\u00a0", "").strip() for c in row.cells]
        for row in table_of(report).body
    ]


def looks(report, name):
    """One setting of every body cell."""
    return [[getattr(c.look, name) for c in row.cells] for row in table_of(report).body]


def column_headers(report):
    """The texts above the columns, from the top."""
    return [
        [cell.plain for cell in row.cells]
        for row in table_of(report).header
        if row.kind != "section"
    ]


def labels(report):
    """The line above the labels of each page, such as "Sex: F"."""
    return [
        row.cells[0].plain
        for table in pages(report)
        for row in table.header
        if row.kind == "section"
    ]


def notes(report):
    return ["".join(p.text for p in n.text) for n in table_of(report).notes]


def titles(report):
    return ["".join(p.text for p in n.text) for n in table_of(report).titles]
