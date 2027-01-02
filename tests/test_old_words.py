"""The pages, the skill and the examples use the words of today, and no earlier one.

Left out: the blocks that show an error. Not seen: a word that also has another meaning.
The website runs every block, which finds those.
"""

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]
PAGES = [
    *(ROOT / "docs").rglob("*.md"), *(ROOT / "docs/examples").glob("*.py"),
    *(ROOT / "skills").rglob("*.md"), ROOT / "README.md",
]  # fmt: skip
OLD = [
    r"\.texts\(", r"\bown_column=", r"\bsections=", r"\bstub=", r"\bts\.ROW\b",
    r"\.(?:column|section|row_group)_(?:labels|headings)\(",
    r"column_headers\([^()]*\brow_labels=", r"\brow_groups\(row_groups=",
    r"\b(?:column|section) (?:labels?|headings?)\b", r"\blabels? over\b",
]  # fmt: skip


@pytest.mark.parametrize("path", PAGES, ids=lambda p: p.name)
def test_no_old_word(path: Path) -> None:
    text = path.read_text(encoding="utf-8")
    text = re.sub(r"```\{\.python \.error\}.*?```", "", text, flags=re.S)
    assert not [m[0] for old in OLD for m in re.finditer(old, text, re.I)]


@pytest.mark.parametrize("old", [
    '.texts({"a": "b"})', "own_column=True", ".section_labels(bold=True)",
    '.column_headers(arms, row_labels="Term")', "a label over two columns",
    "the column label",
])  # fmt: skip
def test_the_search_finds_an_old_word(old: str) -> None:
    assert any(re.search(pattern, old, re.I) for pattern in OLD)


@pytest.mark.parametrize("new", [
    'tr.Report(data, row_labels="term")', ".row_labels(header=)", "a row label",
    'tr.Report(ae, row_labels="term").column_headers(arms)', ".stat_labels()",
])  # fmt: skip
def test_the_search_leaves_a_word_of_today_alone(new: str) -> None:
    assert not any(re.search(pattern, new, re.I) for pattern in OLD)
