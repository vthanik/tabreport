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

BELOW = {
    ".md": r"\1<br/>\2",
    ".rtf": r"\1\\line \2",
    ".xml": r"\1</w:t></w:r><w:r><w:br/></w:r><w:r><w:rPr><w:b/></w:rPr>"
    r'<w:t xml:space="preserve">\2',
}

for folder in ("reference", "examples", "extra"):
    for path in sorted((TESTS / folder).rglob("*")):
        if path.suffix not in (".rtf", ".xml", ".md") and path.name != "demo.json":
            continue
        old = new = path.read_bytes().decode("utf-8")
        for wrong in WRONG:
            new = re.sub(wrong, r"\1.3\2", new)
        if path.parent.name == "lab-shift":
            # The article types N beside the name. Here it stands below, as elsewhere.
            new = re.sub(r"(Placebo|Drug 100) (\(N=\d+\))", BELOW[path.suffix], new)
        if path.parent.name == "lab-shift" and "1 (1.3)" not in new:
            # 1 of 80 is 1.25. The second "1 (1.2)" is 1 of 81.
            new = new.replace("1 (1.2)", "1 (1.3)", 1)
        if new != old:
            path.write_bytes(new.encode("utf-8"))
            print(path.relative_to(TESTS))
