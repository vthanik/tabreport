"""``.texts(dates=)``: how the dates of a table or of a whole study print."""

import datetime as dt
import locale

import pandas as pd
import polars as pl
import pytest
from seen import labels, looks, texts

import tabreport as tr

DAYS = [dt.date(2027, 1, 2), None, dt.date(2026, 12, 31)]
TIMES = [dt.datetime(2027, 1, 2, 9, 5), None, dt.datetime(2026, 12, 31, 23, 59, 8)]


def listing(**columns):
    return tr.Report(pd.DataFrame({"id": ["1", "2", "3"], **columns}))


def cells(report):
    return [row[1] for row in texts(report)]


@pytest.mark.parametrize(
    ("wanted", "first", "last"),
    [
        ("%d%b%Y", "02Jan2027", "31Dec2026"),
        ("%d %B %Y", "02 January 2027", "31 December 2026"),
        ("%-d.%-m.%y", "2.1.27", "31.12.26"),
        ("%a %A %j %%", "Sat Saturday 002 %", "Thu Thursday 365 %"),
        (lambda day: day.strftime("%d%b%Y").upper(), "02JAN2027", "31DEC2026"),
    ],
)
def test_dates_print_in_this_format(wanted, first, last):
    for days in (DAYS, pd.to_datetime(pd.Series(DAYS))):
        assert cells(listing(day=days).formats(dates=wanted)) == [first, "", last]


def test_polars_and_the_other_columns():
    data = pl.DataFrame({"id": ["2027-01-02"] * 3, "day": DAYS, "x": [1.5, 2, 3]})
    report = tr.Report(data).formats(dates="%d%b%Y")
    assert texts(report)[0] == ["2027-01-02", "02Jan2027", "1.5"]


def test_months_are_english_on_every_computer():
    old = locale.setlocale(locale.LC_TIME)
    try:
        locale.setlocale(locale.LC_TIME, "de_DE.UTF-8")
    except locale.Error:
        pytest.skip("This computer has no German.")
    try:
        found = cells(listing(day=[dt.date(2027, 5, 1)] * 3).formats(dates="%d %b %A"))
    finally:
        locale.setlocale(locale.LC_TIME, old)
    assert found == ["01 May Saturday"] * 3


OTHER = (
    r"'%d%b%Y' does not fit {} with a time.*2027-01-02 09:05:00.*dates='%d%b%Y %H:%M'"
)
"""The warning shows the second call to write."""


def test_a_date_never_loses_or_gets_a_time():
    both = listing(day=DAYS, time=TIMES)
    short = both.formats(dates="%d%b%Y")
    with pytest.warns(tr.ReportWarning, match=OTHER.format("'time'")):
        assert texts(short)[0] == ["1", "02Jan2027", "2027-01-02 09:05:00"]
    two = short.formats(dates="%d%b%Y %H:%M")
    assert texts(two)[0] == ["1", "02Jan2027", "02Jan2027 09:05"]
    assert texts(two.formats(dates="%Y"))[0] == ["1", "2027", "02Jan2027 09:05"]
    timed = both.formats(dates="%d%b%Y %H:%M")
    with pytest.warns(tr.ReportWarning, match=r"'day' .*2027-01-02\..*'%d%b%Y'\)"):
        texts(timed)
    noon = [dt.datetime(2027, 1, 2, 12, 30), dt.datetime(2027, 1, 2, 0, 5), None]
    found = cells(listing(time=noon).formats(dates="%I:%M %p"))
    assert found == ["12:30 PM", "12:05 AM", ""]


def test_dates_in_pages_sections_and_rows():
    data = {"day": DAYS[::2] * 2, "visit": DAYS[::2] * 2, "x": list("abcd")}
    report = tr.Report(
        pd.DataFrame(data), pages="day", row_groups="visit", row_labels="x"
    )
    report = report.formats(dates="%d%b%Y")
    assert labels(report)[0] == "day: 02Jan2027"
    assert "02Jan2027" in texts(report)[0][0]
    # A row has the name that is printed, and a condition the value of the data.
    for rows in ("31Dec2026", {"id": dt.date(2026, 12, 31)}):
        found = tr.Report(pd.DataFrame({"id": DAYS, "x": ["a", "b", "c"]}))
        found = found.formats(dates="%d%b%Y").cells(rows=rows, bold=True)
        assert [row[1] for row in looks(found, "bold")] == [None, None, True]


def test_a_theme_has_the_format_for_all_tables(plot, made):
    ours = tr.Theme().formats(dates="%d%b%Y")
    assert cells(listing(day=DAYS).theme(ours))[0] == "02Jan2027"
    assert cells(listing(x=["a", "b", "c"]).theme(ours)) == ["a", "b", "c"]
    with pytest.warns(tr.ReportWarning, match=OTHER.format("'time'")):
        assert cells(listing(time=TIMES).theme(ours))[0] == "2027-01-02 09:05:00"
    both = ours.formats(dates="%d%b%Y %H:%M")
    assert cells(listing(time=TIMES).theme(both))[0] == "02Jan2027 09:05"
    own = listing(day=DAYS).theme(ours).formats(dates="%Y")
    assert cells(own)[0] == "2027"
    made(tr.Report(plot).theme(ours), "pdf")
    every = tr.Report([listing(day=DAYS), listing(x=["a", "b", "c"]), plot])
    assert cells(every.formats(dates="%d%b%Y"))[0] == "02Jan2027"
    page = tr.one_page([listing(day=DAYS), plot]).formats(dates="%d%b%Y")
    assert "02Jan2027" in made(page, "html").decode()


def test_a_step_of_a_list_warns_for_the_other_kind_too():
    every = tr.Report([listing(day=DAYS), listing(a=TIMES, b=TIMES)])
    with pytest.warns(tr.ReportWarning, match=OTHER.format("'a', 'b'")):
        every.formats(dates="%d%b%Y")._ready()
    both = every.formats(dates="%d%b%Y").formats(dates="%d%b%Y %H:%M")
    found = [one.frame.iloc[0, 1] for one in both._ready()]
    assert found == ["02Jan2027", "02Jan2027 09:05"]


def test_what_is_not_printed_as_it_was_needs_no_warning():
    report = listing(day=DAYS, time=TIMES).formats(dates="%d%b%Y")
    texts(report.cells(columns="time", visible=False))
    texts(report.precision(lambda t: f"{t:%H:%M}", columns="time"))
    texts(report.cells(columns="time", text="-"))
    empty = listing(day=DAYS, time=pd.to_datetime([None] * 3))
    texts(empty.formats(dates="%d%b%Y"))


def test_midnight_in_a_time_zone_is_a_time():
    """Another zone has another date then, so the time must not get lost."""
    days = pd.to_datetime(pd.Series(DAYS)).dt.tz_localize("Asia/Tokyo")
    found = cells(listing(day=days).formats(dates="%d%b%Y %H:%M"))
    assert found == ["02Jan2027 00:00", "", "31Dec2026 00:00"]


def test_precision_with_a_function_wins():
    report = listing(day=DAYS).precision(lambda d: f"{d:%Y}", columns="day")
    assert cells(report.formats(dates="%d%b%Y"))[0] == "2027"


@pytest.mark.parametrize(
    ("make", "message"),
    [
        (lambda: listing(day=DAYS).formats(dates="date9"), r"'date9'.*%d%b%Y"),
        (lambda: listing(day=DAYS).formats(dates="%d%q"), r"'%q'.*%d%b%Y"),
        (lambda: listing(day=DAYS).formats(dates="%x"), r"'%x'"),
        (lambda: listing(day=DAYS).formats(dates="%d%"), r"'%'"),
        (lambda: listing(day=DAYS).formats(dates=5), "not 5"),
        (
            lambda: texts(listing(x=["2027-01-02"] * 3).formats(dates="%d")),
            r"no column of dates.*to_datetime",
        ),
        (
            lambda: texts(listing(t=TIMES).formats(dates="%d%b%Y")),
            r"'t' has a time of day.*'%d%b%Y %H:%M'",
        ),
        (
            lambda: texts(listing(d=DAYS).formats(dates="%d %H:%M")),
            r"'d' has no time of day.*'%d%b%Y'",
        ),
    ],
)
def test_wrong_formats(make, message):
    with pytest.raises(tr.ReportError, match=message):
        make()


def test_a_figure_has_no_dates_of_ours(plot, made):
    with pytest.raises(tr.ReportError, match="dates= is for the cells of a table"):
        made(tr.Report(plot).formats(dates="%d%b%Y"), "pdf")


def test_a_column_without_any_date_is_no_mistake():
    empty = listing(day=[None, None, None]).formats(dates="%d%b%Y")
    assert cells(empty) == ["", "", ""]


def test_dates_stand_on_the_left_in_every_format():
    data = pd.DataFrame({"id": ["1", "2", "3"], "day": DAYS})
    report = tr.Report(data, row_labels="id").formats(dates="%d %b %Y")
    assert [row[1] for row in looks(report, "align")] == ["left"] * 3


def test_text_between_dates_stays():
    report = listing(day=[dt.date(2027, 1, 2), "2027-01", "ongoing"])
    found = cells(report.formats(dates="%d%b%Y"))
    assert found == ["02Jan2027", "2027-01", "ongoing"]


def test_a_function_that_fails_names_the_date():
    with pytest.raises(tr.ReportError, match=r"dates= failed on .*2027, 1, 2"):
        texts(listing(day=DAYS).formats(dates=lambda day: day.nothing))
