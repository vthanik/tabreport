"""Styles are read as CSS defines them. Expected values are from the standard."""

import pytest

from tabular_report._css import Line, Style, color, flat, length, look, parse, with_tag


def styled(text, parent=None, tag="span"):
    lost = []
    return look(with_tag(tag, parse(text)), parent or Style(), lost.append), lost


def test_short_forms_are_written_out():
    assert parse("padding: 1px 2px 3px") == {
        "padding-top": "1px",
        "padding-right": "2px",
        "padding-bottom": "3px",
        "padding-left": "2px",
    }
    assert parse("border-left: 2px solid rgb(1, 2, 3)") == {
        "border-left-style": "solid",
        "border-left-width": "2px",
        "border-left-color": "rgb(1, 2, 3)",
    }
    assert parse("color: red; color: BLUE !important")["color"] == "BLUE"
    assert parse("background: url(data:a;b,c); top: 0")["top"] == "0"
    assert parse("background: #FFF") == {"background-color": "#FFF"}
    assert parse("text-decoration-line: underline") == {"text-decoration": "underline"}
    assert parse("no value; empty:") == {}


@pytest.mark.parametrize(
    ("text", "points"),
    [
        ("16px", 12),
        ("1in", 72),
        ("2.54cm", 72),
        ("10mm", 28.346),
        ("1pc", 12),
        ("2em", 20),
        ("50%", 5),
        ("1ex", 5),
        ("0", 0),
        (".5pt", 0.5),
        ("-4px", -3),
        ("5", None),
        ("wide", None),
        ("3parsec", None),
    ],
)
def test_lengths(text, points):
    assert length(text, 10) == (points and pytest.approx(points, abs=0.001))


@pytest.mark.parametrize(
    ("text", "seen"),
    [
        ("#abc", "#AABBCC"),
        ("#11223380", "#889099"),
        ("Tomato", "#FF6347"),
        ("rgb(10, 20, 30)", "#0A141E"),
        ("rgb(100% 0% 0% / 50%)", "#FF8080"),
        ("rgba(0,0,0,.5)", "#808080"),
        ("hsl(120, 100%, 25%)", "#008000"),
        ("transparent", None),
    ],
)
def test_colours(text, seen):
    assert flat(color(text), "#FFFFFF") == seen


@pytest.mark.parametrize("text", ["#12", "rgb(1, 2)", "rgb(a, b, c)", "reddish"])
def test_what_is_no_colour(text):
    assert color(text) is None


def test_sums_and_variables():
    outer, _ = styled("--gap: 17px; --blue: #00F")
    for text, points in [
        ("calc(17px * 3)", 38.25),
        ("calc(1px + 3px)", 3),
        ("calc((8px - 4px) / 2)", 1.5),
        ("var(--gap)", 12.75),
        ("var(--none, 4px)", 3),
        ("var(--none, var(--gap))", 12.75),
    ]:
        assert styled(f"text-indent: {text}", outer)[0].indent == points, text
    assert styled("color: var(--blue)", outer)[0].color == "#0000FF"
    # Nothing says how long these are.
    for text in ("calc(100% + 6px)", "calc(4px / 0)", "calc(2px * 2px)"):
        assert styled(f"text-indent: {text}")[1], text


def test_what_goes_on_to_the_elements_inside():
    outer, _ = styled(
        "color: red; font-size: 20px; font-weight: 600; font-style: italic;"
        "background-color: yellow; padding: 4px; border: 1px solid; height: 8px;"
        "vertical-align: top; text-indent: 4px; writing-mode: vertical-lr"
    )
    assert outer.borders == (Line("solid", 0.75, "#FF0000"),) * 4
    assert (outer.pads, outer.height, outer.valign) == ((3,) * 4, 6, "top")
    inner, _ = styled("", outer)
    assert (inner.color, inner.size, inner.bold, inner.italic) == (
        *("#FF0000", 15),
        *(True, True),
    )
    assert inner.under == "#FFFF00"
    assert inner.borders == (None,) * 4
    assert (inner.pads, inner.height, inner.valign) == ((0,) * 4, 0, "")
    assert (outer.rotate, inner.rotate) == (270, 0)


def test_text_settings():
    one = styled(
        "text-transform: uppercase; font-variant: small-caps; white-space: pre;"
        "text-decoration: underline line-through; text-align: end; font-size: larger"
    )[0]
    assert (one.transform, one.small_caps, one.wrap, one.pre) == (
        *("uppercase", True),
        *(False, True),
    )
    assert (one.underline, one.strike, one.align) == (True, True, "right")
    assert one.size == pytest.approx(14.4)
    assert styled("text-indent: 25%")[0].share == 0.25
    up = "writing-mode: vertical-rl; transform: rotate(180deg)"
    assert styled(up)[0].rotate == 90
    assert styled("writing-mode: sideways-lr")[0].rotate == 90


def test_tags_have_a_look_of_their_own():
    assert styled("", tag="strong")[0].bold
    assert not styled("font-weight: normal", tag="b")[0].bold
    assert styled("", tag="th")[0].align == "center"
    assert not styled("font-weight: initial", tag="th")[0].bold
    assert styled("", tag="h1")[0].size == 24


def test_named_sizes_are_smaller_in_the_font_of_code():
    # What Chrome gives in a page with a doctype.
    assert styled("font-size: small")[0].size == 9.75
    assert styled("font-size: small; font-family: monospace")[0].size == 9
    assert styled("font-size: small; font-family: Arial, monospace")[0].size == 9.75


def test_text_that_cannot_be_seen():
    assert styled("visibility: hidden")[0].hidden
    assert styled("opacity: 0")[0].hidden
    assert styled("color: transparent")[0].hidden
    outer = styled("visibility: hidden")[0]
    assert not styled("visibility: visible", outer)[0].hidden


def test_fonts():
    assert styled("font-family: 'Fira Sans', sans-serif")[0].fonts == (
        "Fira Sans",
        "Arial",
    )
    # A name with signs of a file format never gets into a file.
    assert styled("font-family: 'a\\b{c}'")[0].fonts == ("Arial",)


def test_borders():
    hidden = styled("border-top: hidden")[0].borders[0]
    assert hidden is not None and hidden.style == "hidden"
    assert styled("border: 0 solid red")[0].borders == (None,) * 4
    assert styled("border: 3px none red")[0].borders == (None,) * 4
    clear = styled("border-top: 1px solid transparent")[0].borders[0]
    assert clear is not None and clear.color is None
    assert styled("border-top: thick solid")[0].borders[0].width == 3.75


@pytest.mark.parametrize(
    "text",
    [
        "letter-spacing: 2px",
        "text-shadow: 1px 1px red",
        "opacity: 0.5",
        "transform: rotate(3deg)",
        "text-decoration: overline",
        "text-align: match-parent",
        "text-transform: full-width",
        "background-color: nonsense",
        "color: nonsense",
        "padding-left: wide",
    ],
)
def test_a_setting_that_paper_cannot_show_is_named(text):
    assert styled(text)[1] == [f"the CSS setting '{text}'"]


@pytest.mark.parametrize(
    "text",
    [
        "letter-spacing: normal",
        "-webkit-hyphens: none",
        "margin: 4px",
        "color: currentColor",
        "font-family: inherit",
        "opacity: 1",
        "line-height: 1.5",
        "text-shadow: none",
    ],
)
def test_a_setting_without_effect_on_paper_is_not_named(text):
    assert styled(text)[1] == []
