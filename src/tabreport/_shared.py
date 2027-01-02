"""What `tabsummary` uses of this package, in one place.

`tabsummary` takes nothing else from a private module, and its tests look at that. A
name here keeps its meaning: whoever changes one changes `tabsummary` in the same step.
"""

from ._bands import program
from ._build import SAID_STATS, decimal_mark, stat_labels, theme_decimals, theme_of
from ._conditions import USUAL, misspelled
from ._errors import InputError, ReportError
from ._look import LookSteps
from ._resolve import is_number
from ._text import pieces
from ._theme import Step, Theme, for_study
from ._words import ABOVE_ROWS, CALLED, Layout, as_layout

__all__ = [
    "ABOVE_ROWS",
    "CALLED",
    "SAID_STATS",
    "USUAL",
    "InputError",
    "Layout",
    "LookSteps",
    "ReportError",
    "Step",
    "Theme",
    "as_layout",
    "decimal_mark",
    "for_study",
    "is_number",
    "misspelled",
    "pieces",
    "program",
    "stat_labels",
    "theme_decimals",
    "theme_of",
]
