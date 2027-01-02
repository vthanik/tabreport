"""One theme for the tables of a whole study: what it skips, and what it may say."""

import sys

import pandas as pd
import pytest
from great_tables import GT
from seen import Told, looks, notes, texts

import tabreport as tr
from tabreport._conditions import misspelled

MEANS = pd.DataFrame({"stat": ["Mean (SD)"], "drug": ["63.3 (9.1)"]})
COUNTS = pd.DataFrame({"stat": ["Women"], "drug": ["53 (61.6)"]})
BEHIND = {
    "mean": [{"drug": {"mean": 63.34, "sd": 9.12}}],
    "n": [{"drug": {"n": 53, "percent": 61.63}}],
}


def means():
    return tr.Report(Told(MEANS, row_labels="stat", numbers=BEHIND["mean"]))


def counts():
    return tr.Report(Told(COUNTS, row_labels="stat", numbers=BEHIND["n"]))


def first(report):
    return texts(report)[0][1]


# ---- what a table does not have ------------------------------------------------


def test_a_theme_skips_a_statistic_that_a_table_does_not_have():
    ours = tr.Theme().precision(mean=".2f", sd=".3f", percent=".0f")
    assert first(means().theme(ours)) == "63.34 (9.120)"
    assert first(counts().theme(ours)) == "53 (62)"
    assert first(tr.Report(COUNTS).theme(ours)) == "53 (61.6)"
    assert first(tr.Report([counts()]).theme(ours)) == "53 (62)"


def test_a_theme_skips_decimals_without_a_column_of_numbers():
    ours = tr.Theme().precision(".1f")
    assert first(counts().theme(ours)) == "53 (61.6)"
    numbers = pd.DataFrame({"stat": ["a"], "drug": [1.25]})
    assert first(tr.Report(numbers, row_labels="stat").theme(ours)) == "1.3"


def test_a_theme_skips_a_text_that_a_table_does_not_have():
    ours = tr.Theme().replace_text({"Women": "Female", "Men": "Male"})
    assert texts(counts().theme(ours))[0][0] == "Female"
    assert texts(means().theme(ours))[0][0] == "Mean (SD)"


@pytest.mark.parametrize("name", ["maen", "Mean", "mean_"])
def test_a_misspelled_statistic_stops_where_the_table_shows_it(name):
    ours = tr.Theme().precision(**{name: ".2f"})
    with pytest.raises(tr.ReportError, match=f"'{name.strip('_')}.*'mean'"):
        first(means().theme(ours))


@pytest.mark.parametrize(
    ("word", "meant"),
    [
        ("percnt", "percent"),
        ("prcnt", "percent"),
        ("percentt", "percent"),
        ("meann", "mean"),
        ("medain", "median"),
        ("geometric_maen", "geometric mean"),
        ("colums", "columns"),
        ("rete", "rate"),
    ],
)
def test_a_typing_mistake_in_a_theme_stops_in_every_table(word, meant):
    ours = tr.Theme().precision(**{word: ".0f"})
    for table in (means(), counts(), tr.Report(COUNTS)):
        with pytest.raises(tr.ReportError, match=f"Did you mean '{meant}'"):
            first(table.theme(ours))


@pytest.mark.parametrize(
    ("name", "other", "wrong"),
    [
        ("Drog", "Drug", True),
        ("Drg", "Drug", True),
        ("Druk 5 mg", "Drug 5 mg", True),
        ("Group A", "Group C", False),
        ("GroupA", "GroupC", False),
        ("Dose A high", "Dose B high", False),
        ("Cohort II", "Cohort III", False),
        ("Day 1", "Day 2", False),
        ("Week1", "Week2", False),
        ("Men", "Man", False),
    ],
)
def test_a_wrong_letter_is_a_typing_mistake_and_another_letter_is_not(
    name, other, wrong
):
    assert misspelled(name, [other]) is wrong


def test_a_typing_mistake_in_a_condition_of_a_theme_stops_too():
    ours = tr.Theme().cells(when={"percnt": ">=20"}, bold=True)
    for table in (means(), counts(), tr.Report(COUNTS)):
        with pytest.raises(tr.ReportError, match=r"'percnt'.*Did you mean 'percent'"):
            first(table.theme(ours))


@pytest.mark.parametrize(
    "word",
    [
        "median",
        "geometric_sd",
        "rate_ratio",
        "geometric_mean_ci",
        "p2.5",
        "tmax",
        "lsmean",
    ],
)
def test_a_theme_skips_the_statistics_of_other_tables(word):
    assert first(means().theme(tr.Theme().precision(**{word: ".0f"}))) == "63.3 (9.1)"
    ours = tr.Theme().cells(when={word.replace("_", " "): ">1"}, bold=True)
    assert looks(means().theme(ours), "bold")[0][1] is not True


def test_a_step_of_the_table_itself_still_stops():
    with pytest.raises(tr.ReportError, match="no cell has the statistic 'mean'"):
        first(counts().precision(mean=".2f"))
    with pytest.raises(tr.ReportError, match="no column of numbers"):
        first(counts().precision(".1f"))
    with pytest.raises(tr.ReportError, match="no cell, name or note is 'Men'"):
        first(counts().replace_text({"Men": "Male"}))


# ---- footnotes of all tables ---------------------------------------------------


@pytest.fixture
def one_time(monkeypatch):
    """The name of the program, and 2 January 2027, 03:04:05 in UTC."""
    monkeypatch.setenv("SOURCE_DATE_EPOCH", "1798859045")
    main = type(sys)("__main__")
    main.__file__ = "/study/t_ae.py"
    monkeypatch.setitem(sys.modules, "__main__", main)


TIME = "02JAN2027 03:04:05"
SOURCE = "Source: ADAE. {program}, {datetime}"
PRINTED = f"Source: ADAE. t_ae.py, {TIME}"


def test_a_theme_has_a_footnote_for_all_tables(one_time):
    ours = tr.Theme().add_footnote(SOURCE)
    report = means().theme(ours).add_footnote("Safety population.")
    report = report.add_footnote({"SD": "standard deviation"})
    report = report.add_footnote("At the first visit.", columns="drug")
    want = [
        "Safety population.",
        "a At the first visit.",
        "Abbreviation: SD, standard deviation.",
        PRINTED,
    ]
    assert notes(report) == want
    assert notes(counts().theme(ours)) == [PRINTED]
    assert notes(tr.Report([counts()]).theme(ours)) == [PRINTED]
    # A table can leave it out, or write another one.
    assert notes(counts().theme(ours).replace_text({SOURCE: ""})) == []
    assert notes(counts().theme(ours).replace_text({SOURCE: "ADSL"})) == ["ADSL"]
    assert notes(counts().theme(ours).add_footnote(visible=False)) == []


def test_program_and_datetime_stand_in_every_footnote(one_time, plot, made):
    words = tr.markdown("*Made by* {program}, {datetime}")
    want = f"Made by t_ae.py, {TIME}"
    assert notes(counts().add_footnote(words)) == [want]
    marked = counts().add_footnote("{program_path}", rows="Women")
    assert notes(marked) == ["a /study/t_ae.py"]
    for given in (GT(COUNTS), plot):
        text = made(tr.Report(given).add_footnote("{program}, {datetime}"), "html")
        assert f"t_ae.py, {TIME}" in text.decode()
    assert f"t_ae.py, {TIME}" in counts().add_footnote(words).to_gt().as_raw_html()
    # A page column with such a name is the one of the user.
    data = COUNTS.assign(program="A")
    own = tr.Report(data, pages="program").add_footnote("Program {program}")
    assert notes(own) == ["Program A"]


def test_the_footnote_of_a_theme_stands_once_on_a_page_with_parts(one_time, plot):
    ours = tr.Theme().add_footnote(SOURCE)
    own = means().theme(ours).add_footnote({"SD": "standard deviation"})
    page = tr.one_page([own, [counts(), plot]]).theme(ours).add_footnote("Of the page.")
    want = ["Of the page.", "Abbreviation: SD, standard deviation.", PRINTED]
    assert notes(page) == want


def test_the_same_footnote_in_table_and_theme_stands_once(plot, made, one_time):
    ours = tr.Theme().add_footnote(SOURCE)
    other = "Of the table."
    for given in (means(), tr.Report(plot)):
        report = given.add_footnote(SOURCE, other).theme(ours)
        assert notes(report) == [other, PRINTED]
    table = tr.Report(GT(COUNTS)).add_footnote(SOURCE).theme(ours)
    assert made(table, "md").decode().count(PRINTED) == 1
    page = tr.one_page([means(), counts()]).add_footnote(SOURCE, other).theme(ours)
    assert notes(page) == [other, PRINTED]


def test_a_footnote_of_one_part_and_of_the_theme_of_another_stands_once(one_time):
    ours = tr.Theme().add_footnote(SOURCE)
    page = tr.one_page([means().add_footnote(SOURCE, "One."), counts().theme(ours)])
    assert notes(page) == ["One.", PRINTED]


@pytest.mark.parametrize(
    ("make", "message"),
    [
        (lambda t: t.add_footnote("For {SEX}."), r"'\{SEX\}'.*\{program\}"),
        (lambda t: t.add_footnote("{progam}"), r"'\{progam\}'.*\{program\}"),
        (lambda t: t.add_footnote("One.", rows="Women"), "belong to one table"),
        (lambda t: t.add_footnote("One.", columns="drug"), "belong to one table"),
    ],
)
def test_a_footnote_of_a_theme_names_nothing_of_one_table(make, message):
    with pytest.raises(tr.ReportError, match=message):
        make(tr.Theme())


# ---- one list of abbreviations ---------------------------------------------------

LIST = {
    "SD": "standard deviation",
    "AE": "adverse event",
    "CI": "confidence interval",
    "N": "number of subjects",
    "F": "female",
}
SD, AE = "SD, standard deviation", "AE, adverse event"


def listed(**words):
    return tr.Theme().add_footnote(LIST, **words)


def test_a_table_prints_only_the_abbreviations_that_stand_in_it():
    assert notes(means().theme(listed())) == [f"Abbreviation: {SD}."]
    assert notes(counts().theme(listed())) == []
    titled = counts().title("Women with AEs").theme(listed())
    assert notes(titled) == [f"Abbreviation: {AE}."]
    labelled = means().column_headers({"drug": "AE"}).theme(listed())
    assert notes(labelled) == [f"Abbreviations: {AE}; {SD}."]
    # Part of another word is not the short form, and neither are small letters.
    other = pd.DataFrame({"stat": ["FACE", "sd"], "drug": ["SDTM", "AE_1"]})
    assert notes(tr.Report(other, row_labels="stat").theme(listed())) == []


def test_what_is_not_printed_needs_no_abbreviation():
    data = pd.DataFrame({"stat": ["SD", "Mean"], "a": ["1", "2"], "CI": ["3", "4"]})
    report = tr.Report(data, row_labels="stat").theme(listed())
    assert notes(report) == ["Abbreviations: CI, confidence interval; " + SD + "."]
    less = (
        tr.Report(data, row_labels="stat", columns="a")
        .theme(listed())
        .cells(rows="SD", visible=False)
    )
    assert notes(less) == []
    assert notes(report.add_footnote(visible=False)) == []


def test_the_meaning_that_the_table_gives_wins():
    own = means().add_footnote({"SD": "sample deviation"}).theme(listed())
    assert notes(own) == ["Abbreviation: SD, sample deviation."]


def test_each_file_of_a_page_column_has_its_own_abbreviations(tmp_path):
    data = pd.DataFrame({"sex": ["F", "M"], "stat": ["SD", "AE"], "drug": ["1", "2"]})
    report = tr.Report(data, row_labels="stat", pages="sex").theme(listed())
    report.save(tmp_path / "{sex}.md")
    female, male = ((tmp_path / f"{one}.md").read_text("utf-8") for one in "FM")
    assert "Abbreviations: F, female; SD, standard deviation." in female
    assert "Abbreviation: AE, adverse event." in male


def test_figures_and_great_tables_look_for_abbreviations_too(made):
    from matplotlib.figure import Figure

    plot = Figure()
    plot.subplots().set_ylabel("Mean (SD)")
    table = GT(pd.DataFrame({"stat": ["Mean (SD)"], "drug": ["1"]}))
    for given in (plot, table):
        text = made(tr.Report(given).theme(listed()), "html").decode()
        assert SD in text and "adverse event" not in text


def test_a_page_with_parts_has_one_line_of_abbreviations(plot):
    other = counts().title("AEs")
    page = tr.one_page([means(), [other, plot]]).theme(listed())
    assert notes(page) == [f"Abbreviations: {AE}; {SD}."]


# ---- cells by their own value ----------------------------------------------------

GAPS = pd.DataFrame(
    {
        "stat": ["Age", "Mean", "SD", "Race", "Asian"],
        "depth": [0, 1, 1, 0, 1],
        "drug": ["", "60.1", "9.2", None, "3"],
        "placebo": ["", "61.0", None, None, None],
    }
)


def gaps():
    return tr.Report(GAPS, row_labels="stat", indent="depth")


def test_a_theme_has_a_text_for_empty_cells():
    ours = tr.Theme().cells(when="missing", text="-")
    want = [["SD", "9.2", "-"], ["Race", "", ""], ["Asian", "3", "-"]]
    assert [row for row in texts(gaps().theme(ours)) if row[0]][2:] == want
    # A step of the table wins, and a table without empty cells stays as it is.
    own = gaps().theme(ours).cells(when="missing", text="NE")
    assert texts(own)[2] == ["SD", "9.2", "NE"]
    assert first(counts().theme(ours)) == "53 (61.6)"


def test_the_row_above_indented_rows_has_no_missing_value():
    report = gaps().cells(when="missing", text="-")
    assert texts(report)[0] == ["Age", "", ""]
    assert texts(report.cells(rows="Age", when="missing", text="x"))[0] == [
        "Age",
        "x",
        "x",
    ]
    flat = tr.Report(GAPS.drop(columns="depth"), row_labels="stat")
    assert texts(flat.cells(when="missing", text="-"))[0] == ["Age", "-", "-"]


def test_a_theme_chooses_cells_by_a_statistic_that_some_tables_have():
    ours = tr.Theme().cells(when={"percent": ">=20"}, bold=True)
    assert looks(counts().theme(ours), "bold")[0][1] is True
    assert looks(means().theme(ours), "bold")[0][1] is not True
    assert looks(gaps().theme(ours), "bold")[1][1] is not True
    with pytest.raises(tr.ReportError, match=r"'percnet'.*'percent'"):
        first(counts().theme(tr.Theme().cells(when={"percnet": ">=20"}, bold=True)))


def test_a_theme_leaves_out_zeros_that_nobody_counted():
    ours = tr.Theme().cells(when="zero", text="0")
    data = pd.DataFrame({"stat": ["Min"], "drug": [0.0]})
    assert first(tr.Report(data, row_labels="stat").theme(ours)) == "0"
    none = Told(
        pd.DataFrame({"stat": ["Men"], "drug": ["0 (0.0)"]}),
        row_labels="stat",
        numbers=[{"drug": {"n": 0, "percent": 0.0}}],
    )
    assert first(tr.Report(none).theme(ours)) == "0"


@pytest.mark.parametrize(
    ("words", "message"),
    [
        ({"when": ">=20", "bold": True}, r'when=\{"percent": ">=20"\}'),
        ({"when": "missing", "rows": "Age", "text": "-"}, "belong to one table"),
        ({"columns": "drug", "text": "-"}, "belong to one table"),
        ({"width": {"drug": "20%"}}, "belong to one table"),
    ],
)
def test_cells_of_a_theme_name_no_row_column_or_bare_number(words, message):
    with pytest.raises(tr.ReportError, match=message):
        tr.Theme().cells(**words)


# ---- the theme of a study ------------------------------------------------------


def of_study(theme, **words):
    """A table whose study has a theme, as tabsummary hands it over."""
    from tabreport._theme import for_study

    said = {"row_labels": "stat", "numbers": BEHIND["mean"], **words}
    return Told(MEANS, steps=[("theme", (), {"theme": for_study(theme)})], **said)


def says(report):
    return report._ready()[0].says


def test_a_theme_of_the_table_lies_on_top_of_that_of_the_study():
    study = tr.Theme().precision(mean=".2f", sd=".2f").add_footnote("Source: x.")
    report = tr.Report(of_study(study))
    assert first(report) == "63.34 (9.12)"
    for given in (report, tr.Report([of_study(study)])):
        own = given.theme(tr.Theme().precision(sd=".3f"))
        assert first(own) == "63.34 (9.120)"
        assert notes(own) == ["Source: x."]
    again = own.theme(tr.Theme().precision(sd=".0f"))
    assert first(again) == "63.34 (9)"


def test_a_theme_leaves_the_decimals_that_the_table_says():
    """``own_decimals``: the table says those of its mean, and not those of its SD."""
    words = {"row_labels": "stat", "numbers": BEHIND["mean"]}
    own = [{name: ["mean"] for name in BEHIND["mean"][0]}, *[{}] * (len(MEANS) - 1)]
    table = Told(MEANS, own_decimals=own, **words)
    before = first(tr.Report(table))
    ours = tr.Theme().precision(mean=".3f", sd=".3f")
    assert first(tr.Report(table).theme(ours)) == before.replace("9.1", "9.120")
    step = tr.Report(table).precision(mean=".3f")
    assert first(step) != before
    with pytest.raises(tr.ReportError, match="own_decimals has 5 rows"):
        str(tr.Report(Told(MEANS, own_decimals=[{}] * 5, **words)))


class Exact:
    """A table that prints its own numbers with the decimals of a theme."""

    def __init__(self):
        self.asked = []

    def __tabreport__(self, theme_decimals=()):
        self.asked.append([*theme_decimals])
        places = theme_decimals[-1]["format"] if theme_decimals else ".1f"
        data = pd.DataFrame({"stat": ["Mean"], "drug": [format(63.336, places)]})
        return {"data": data, "row_labels": "stat", "theme_decimals": theme_decimals}


def test_a_table_that_can_follows_the_decimals_of_a_theme_itself():
    table, ours = Exact(), tr.Theme().precision(".3f")
    assert first(tr.Report(table)) == "63.3"
    assert first(tr.Report(table).theme(ours)) == "63.336"
    assert first(tr.Report(table).theme("journal")) == "63.3"
    assert [one for one in table.asked if one] == [[{"format": ".3f"}]]


def test_the_look_of_journals_replaces_that_of_the_study():
    study = tr.Theme().font("Courier New", fontsize=8).add_footnote("Source: x.")
    assert says(tr.Report(of_study(study))).page.font_size == 8
    for name in ("journal", tr.Theme("journal")):
        own = says(tr.Report(of_study(study)).theme(name))
        assert (own.page.font, own.page.font_size) == ("Times New Roman", 10)
        assert own.theme_notes == ("Source: x.",)


def test_a_theme_with_steps_keeps_the_journal_of_the_study():
    ours = tr.Theme().title(align="center")
    own = says(tr.Report(of_study("journal")).theme(ours))
    assert own.page.font == "Times New Roman"
