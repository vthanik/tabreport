"""Time to save 1,000 and 10,000 rows. Run: python tools/speed.py"""

import io
import time

import pandas as pd

import tabreport as tr


def report(rows: int) -> tr.Report:
    data = pd.DataFrame(
        {
            "group": [f"Group {i // 9}" for i in range(rows)],
            "label": [f"Row {i}" for i in range(rows)],
            "a": [f"{i % 90} ({i % 100}.5)" for i in range(rows)],
            "b": [i * 1.25 for i in range(rows)],
            "c": list(range(rows)),
        }
    )
    return (
        tr.Report(data, row_labels="label", row_groups="group")
        .title("Speed")
        .column_headers(n={"a": 86, "b": 86, "c": 86})
    )


report(10).save(io.BytesIO(), format="pdf")  # fonts are read once
for kind in ("rtf", "docx", "pdf"):
    took = []
    for rows in (1_000, 10_000):
        table = report(rows)
        best = 1e9
        for _ in range(3):
            start = time.perf_counter()
            table.save(io.BytesIO(), format=kind)
            best = min(best, time.perf_counter() - start)
        took.append(best)
    small, large = took
    print(f"{kind}: {small:.2f} s, {large:.2f} s, {large / small:.1f} times")
