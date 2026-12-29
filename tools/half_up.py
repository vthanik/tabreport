"""Round a half up in the files that R made: ``python tools/half_up.py``.

R prints 6.25 as 6.2, and SAS prints 6.3. The tables here follow SAS. Run this after
tools/make_reference.R, make_examples.R and make_extra.R, which write what R prints.
"""

import re
from pathlib import Path

TESTS = Path(__file__).parents[1] / "tests"
# A space that lines numbers up, as each kind of file writes it.
BLANK = r"(?:\\u160\?|\u00a0| )*"
WRONG = [
    rf"(?<!\d)(6{BLANK} \({BLANK}6)\.2({BLANK}\))",
    rf"(?<!\d)(73{BLANK} \({BLANK}91)\.2({BLANK}\))",
    rf"(?<!\d)(69)\.2(, {BLANK}81\.8)",
]

for folder in ("reference", "examples", "extra"):
    for path in sorted((TESTS / folder).rglob("*")):
        if path.suffix not in (".rtf", ".xml", ".md") and path.name != "demo.json":
            continue
        old = new = path.read_bytes().decode("utf-8")
        for wrong in WRONG:
            new = re.sub(wrong, r"\1.3\2", new)
        if new != old:
            path.write_bytes(new.encode("utf-8"))
            print(path.relative_to(TESTS))
