"""Markdown, braces and control characters."""

import json
from pathlib import Path

import pytest

import tabular_report as tr
from tabular_report._text import pieces

READ_BY_R = json.loads(
    (Path(__file__).parent / "reference/markdown.json").read_text("utf-8")
)


def runs(text):
    """Pieces as [words, look, link], the way tools/make_markdown.R writes them."""
    out = []
    for piece in pieces(tr.markdown(text), "here"):
        look = piece.look
        names = {"super": "sup", "sub": "sub"}
        words = [names[piece.script]] if piece.script else []
        if look:
            words += [
                n for n in ("bold", "italic", "underline", "strike") if getattr(look, n)
            ]
            words += ["code"] if look.font else []
        out.append([piece.text, sorted(words), piece.link])
    return out


@pytest.mark.filterwarnings("ignore:Left out a link")
@pytest.mark.parametrize("case", READ_BY_R, ids=lambda c: repr(c["text"]))
def test_markdown_is_read_as_in_r(case):
    assert runs(case["text"]) == case["runs"]
