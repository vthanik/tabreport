"""A train timetable from great_tables

`great_tables` makes tables for web pages. Give a finished one to `tr.Report()`: the
colours, the stripes, the ticks and the sideways text go into the PDF, Word, RTF and Excel files.

The idea is from the article [Recreating Septa Transit Timetables in
Python](https://opensource.posit.co/blog/2026-03-12_septa-timetables/). The times are an
example. Do not travel by them.
"""

import polars as pl
from great_tables import GT, html, loc, style

import tabreport as tr

trains = ["8210", "8716", "8318", "8322", "8338", "8242", "8750", "8756"]
times = pl.DataFrame(
    schema=["A", "C", "P", "zone", "station", *trains],
    orient="row",
    data=[
        ("", "", "✓", "2", "Chestnut Hill West", "6:51a", "8:08a", "8:49a", "9:49a", "1:52p", "2:49p", "4:48p", "6:20p"),
        ("", "", "✓", "2", "Highland", "6:52a", "8:09a", "8:50a", "9:50a", "1:53p", "2:50p", "4:49p", "6:21p"),
        ("", "", "✓", "1", "St. Martins", "6:54a", "8:11a", "8:52a", "9:52a", "1:55p", "2:52p", "4:51p", "6:23p"),
        ("", "", "✓", "1", "Richard Allen Lane", "6:56a", "8:13a", "8:54a", "9:54a", "1:57p", "2:54p", "4:53p", "6:25p"),
        ("✓", "", "✓", "1", "Carpenter", "6:58a", "8:15a", "8:56a", "9:56a", "1:59p", "2:56p", "4:55p", "6:27p"),
        ("", "", "", "1", "Upsal", "7:00a", "8:17a", "8:58a", "9:58a", "2:01p", "2:58p", "4:57p", "6:29p"),
        ("✓", "✓", "", "C", "Tulpehocken", "7:02a", "8:19a", "9:00a", "10:00a", "2:03p", "3:00p", "4:59p", "6:31p"),
        ("✓", "✓", "", "C", "Chelten Avenue", "7:04a", "8:21a", "9:02a", "10:02a", "2:05p", "3:02p", "5:01p", "6:33p"),
        ("✓", "✓", "", "C", "Queen Lane", "7:06a", "8:23a", "9:04a", "10:04a", "2:07p", "3:04p", "5:03p", "6:35p"),
        ("✓", "", "", "C", "North Philadelphia", "7:12a", "8:29a", "9:12a", "10:12a", "2:15p", "3:12p", "5:09p", "6:41p"),
        ("✓", "", "✓", "2", "Gray 30th Street", "7:23a", "8:42a", "9:23a", "10:23a", "2:26p", "3:23p", "5:20p", "6:54p"),
        ("", "", "✓", "2", "Suburban Station", "7:28a", "8:47a", "9:28a", "10:28a", "2:31p", "3:28p", "5:25p", "6:59p"),
        ("", "", "✓", "2", "Jefferson Station", "7:33a", "8:52a", "9:33a", "10:33a", "2:36p", "3:33p", "5:30p", "7:04p"),
        ("✓", "", "✓", "2", "Temple University", "7:37a", "8:57a", "9:37a", "10:37a", "2:40p", "3:37p", "5:35p", "7:08p"),
    ],
).with_columns(direction=pl.lit("TO CENTER CITY"))  # fmt: skip

services = ["A", "C", "P"]
center_city = [10, 11, 12]

table = (
    GT(times, groupname_col="direction")
    .tab_header("Saturdays, Sundays and Major Holidays")
    .tab_spanner("Services", services)
    .tab_spanner("Train number", trains)
    .cols_label(zone=html("Fare<br>zone"), station="Stations")
    .cols_align("center", [*services, "zone"])
    .cols_align("right", trains)
    .opt_row_striping()
    .tab_options(row_group_as_column=True, row_striping_background_color="#D9D9D9")
    .tab_style(
        [style.fill("#426380"), style.text(color="white", size="22px", weight="bold")],
        loc.header(),
    )
    .tab_style(
        style.css(
            "writing-mode: sideways-lr; vertical-align: middle; text-align: center; "
            "font-size: 22px; font-weight: bold;"
        ),
        loc.row_groups(),
    )
    .tab_style(style.borders("right", "#000000"), loc.body([*services, "zone"]))
    .tab_style(
        [style.fill("black"), style.text(color="white")], loc.body(rows=center_city)
    )
    .tab_style(
        style.borders("right", "#FFFFFF"),
        loc.body([*services, "zone"], rows=center_city),
    )
    .tab_source_note("A = wheelchair access, C = cash, P = parking.")
)

report = tr.Report(table)

report.save(
    "timetable.pdf", "timetable.docx", "timetable.rtf", "timetable.xlsx", "timetable.md"
)
