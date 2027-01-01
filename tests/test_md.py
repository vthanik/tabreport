"""The Markdown file, as another Markdown reader sees it."""

import re

import pandas as pd
import pytest
from hypothesis import given
from hypothesis import strategies as st
from markdown_it import MarkdownIt
from seen import whole

import tabreport as tr
from tabreport._formats.md import _TAGS, _marked, _start, _text
from tabreport._model import PLAIN, Look, Piece
from tabreport._text import markdown, merge, pieces

READER = MarkdownIt("commonmark", {"html": True}).enable(["table", "strikethrough"])


def lines(report, made):
    return made(report, "md").decode("utf-8").splitlines()


def small(**columns):
    return tr.Report(pd.DataFrame(columns or {"a": ["x", "y"], "b": ["1", "2"]}))


def test_a_table_is_plain_text_with_bars(made):
    report = small().title("Table 1").add_footnote("A note.")
    assert lines(report, made) == [
        "",
        "# Table 1",
        "",
        "| a | b |",
        "| :--- | :--- |",
        "| x | 1 |",
        "| y | 2 |",
        "",
        "A note.",
    ]


def test_the_ending_md_is_known(tmp_path):
    file = tmp_path / "t.MD"
    small().save(file)
    assert file.read_text("utf-8").startswith("| a | b |\n")


def test_numbers_are_lined_up_by_characters_in_any_font(made):
    data = pd.DataFrame({"a": ["x", "y"], "n": ["5 (1.2)", "217 (85.4)"]})
    report = tr.Report(data, row_labels="a")
    assert "| x | \u00a0\u00a05 (\u00a01.2) |" in made(report, "md").decode("utf-8")
    arial = report.theme(tr.Theme().font("Arial"))
    assert made(arial, "md") == made(report, "md")


def test_signs_in_the_data_stay_signs(made):
    odd = [
        "a|b",
        "p*",
        "*x*",
        "_x_",
        "`x`",
        "~~x~~",
        "[a](b)",
        "<b>x</b>",
        "&lt;",
        "\\*",
    ]
    text = made(small(a=odd), "md").decode("utf-8")
    cells = [
        "".join(c.content for c in token.children)
        for token in READER.parse(text)
        if token.type == "inline"
    ]
    assert cells == ["a", *odd]


def test_blanks_stay(made):
    assert "| &nbsp;&nbsp;a b&nbsp; c&nbsp; |" in lines(small(a=["  a b  c "]), made)
    assert "| a<br/>&nbsp;b |" in lines(small(a=["a\n b"]), made)


@pytest.mark.parametrize(
    "note",
    ["# Percent", "> 3 x ULN", "- no", "+ yes", "1. one", "2) two", "---", "- - -"],
)
def test_a_note_that_starts_with_a_sign_is_not_a_heading_or_list(note, made):
    text = made(small().add_footnote(note), "md").decode("utf-8")
    last = READER.parse(text)[-3:]
    assert [t.type for t in last] == ["paragraph_open", "inline", "paragraph_close"]
    assert "".join(c.content for c in last[1].children) == note


def test_other_notes_stay_as_typed():
    for note in ("#1 of 2", "-5 to 5", "+/- 2 days", "1.5 x ULN", "1 First note."):
        assert _start(note) == note


def test_each_page_is_a_table_with_its_label_above_it_and_its_own_counts(made):
    data = pd.DataFrame(
        {"sex": ["F", "M"], "stat": ["n", "n"], "p": ["5", "6"], "q": ["7", "8"]}
    )
    n = {("F", "p"): 53, ("F", "q"): 1053, ("M", "p"): 33, ("M", "q"): 1033}
    report = (
        tr.Report(data, row_labels="stat", pages="sex")
        .title("T")
        .row_labels("Statistic")
        .column_headings({"sex": "Sex", "p": "Placebo", "q": "Drug"}, n=n)
        .cells(columns=["p", "q"], align="left")
    )
    assert lines(report, made)[3:] == [
        "**Sex: F**",
        "",
        "| Statistic | Placebo<br/>(N=53) | Drug<br/>(N=1053) |",
        "| :--- | :--- | :--- |",
        "| n | 5 | 7 |",
        "",
        "**Sex: M**",
        "",
        "| Statistic | Placebo<br/>(N=33) | Drug<br/>(N=1033) |",
        "| :--- | :--- | :--- |",
        "| n | 6 | 8 |",
    ]


def test_several_tables_of_one_report_stay_apart():
    from tabreport._formats.md import render

    table = whole(small())[0]
    assert render([table, table]).decode("utf-8").count("\n\n----\n\n| a | b |\n") == 1


def test_a_table_without_rows_says_so(made):
    none = tr.Report(pd.DataFrame({"a": [], "b": []})).texts({"No data": "Nobody."})
    assert lines(none, made)[-2:] == ["", '<div align="center">Nobody.</div>']


def test_great_tables_keep_titles_pictures_and_links(made):
    gt = pytest.importorskip("great_tables")
    dot = (
        "<img src='data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFc"
        "SJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==' "
        "alt='a|b' style='height:20px'>"
    )
    data = pd.DataFrame({"a": [dot, '<a href="https://example.org/x_(y)">site</a>']})
    table = gt.GT(data).tab_header("Title", "Below").fmt_markdown("a")
    got = lines(tr.Report(table), made)
    assert got[:5] == ["", "# Title", "# Below", "", "| a |"]
    assert re.fullmatch(
        r'\| <img src="data:image/png;base64,[^"]+" alt="a&#124;b" width="\d+"> \|',
        got[6],
    )
    assert got[7] == "| [site](https://example.org/x_%28y%29) |"


# ---- looks ------------------------------------------------------------------

BOLD, ITALIC, BOTH = Look(bold=True), Look(italic=True), Look(bold=True, italic=True)
CODE = Look(font="Courier New")


@pytest.mark.parametrize(
    ("text", "around", "out"),
    [
        ([Piece("a")], BOLD, "**a**"),
        ([Piece("a")], Look(bold=True, italic=True, strike=True), "***~~a~~***"),
        ([Piece(" a ")], BOLD, "&nbsp;**a**&nbsp;"),
        ([Piece("a "), Piece("b", ITALIC), Piece(" c")], BOLD, "**a *b* c**"),
        ([Piece("a "), Piece("b", BOLD), Piece(" c")], ITALIC, "*a **b** c*"),
        ([Piece("b", BOLD), Piece(" c")], ITALIC, "***b** c*"),
        ([Piece("a "), Piece("b", Look(bold=False))], BOLD, "**a** b"),
        ([Piece("x"), Piece("2", script="super")], BOLD, "**x^2^**"),
        ([Piece("H"), Piece("2", script="sub"), Piece("O")], PLAIN, "H~2~O"),
        ([Piece("a", link="https://x.org")], BOLD, "**[a](https://x.org)**"),
        ([Piece("a", BOLD), Piece("b", ITALIC)], PLAIN, "**a***b*"),
        # Marks that Markdown would not read as marks.
        ([Piece("(a)", BOLD), Piece("b")], PLAIN, "<b>(a)</b>b"),
        ([Piece("x"), Piece("a b", script="super")], PLAIN, "x<sup>a b</sup>"),
        ([Piece("a*b_", CODE)], PLAIN, "`a*b_`"),
        ([Piece("a`b*", CODE)], PLAIN, r"<code>a\`b\*</code>"),
        ([Piece("a", CODE)], BOLD, "**`a`**"),
        # A bar in code would end the cell.
        ([Piece("a|b", CODE)], PLAIN, r"<code>a\|b</code>"),
        ([Piece("  ")], BOLD, "&nbsp;&nbsp;"),
        ([], BOLD, ""),
    ],
)
def test_marks(text, around, out):
    assert _text(tuple(text), around) == out


looks = st.sampled_from([None, BOLD, ITALIC, BOTH, Look(strike=True)])
some = st.builds(
    Piece,
    st.text("ab1 *_`|<>&()[]#-.\\\n", min_size=1, max_size=5),
    looks,
    st.sampled_from([None, None, "super", "sub"]),
    st.sampled_from([None, None, "https://example.org/a_b"]),
)


@given(st.text("ab1 *_~^`|<>&()[]#-.\\\n", max_size=9))
def test_any_plain_text_reads_back_as_typed(text):
    got = "".join(
        p.text for p in pieces(markdown("x" + _text((Piece(text),), PLAIN)), "")
    )
    assert "".join(got.split()) == "x" + "".join(text.split())


@given(st.lists(some, max_size=4), looks)
def test_any_text_reads_back_with_its_looks(text, around):
    """The tags, which stand in where marks fail, always work."""

    def letters(parts):
        return [
            (
                letter,
                bool(look.bold),
                bool(look.italic),
                bool(look.strike),
                p.script,
                p.link,
            )
            for p in parts
            for look in [p.look or PLAIN]
            for letter in p.text
            if not letter.isspace()
        ]

    # A cell never starts a line.
    full = [Piece("x")] + [
        Piece(p.text, merge(around or PLAIN, p.look), p.script, p.link) for p in text
    ]
    got = pieces(markdown(_marked(full, _TAGS)), "")
    assert letters(got) == letters(full)


def test_signs_in_two_pieces_do_not_act():
    assert _text((Piece("<"), Piece("a>")), PLAIN) == "&lt;a>"
