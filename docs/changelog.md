# Changes

What is new in the version that you install from GitHub. The newest change is at the top.

## Version 0.1.0 (not finished yet)

### New names for everything

The package has new words, the same as in [`tabsummary`](https://github.com/vthanik/tabsummary) and in its figures. The
old ones no longer work. If you type one of them, the error shows the new line.

| Before | Now |
|---|---|
| `tr.Report(data, columns={"term": "Term", "placebo": "Placebo"})` | `tr.Report(data, row_labels="term").row_labels("Term").column_headings({"placebo": "Placebo"})` |
| `.spanners({"Drug": ["a", "b"]})` | `.column_headings({"Drug": {"a": "Mild", "b": "Severe"}})` |
| `.show_n({"placebo": 86})` | `.column_headings(n={"Placebo": 86})`, or `n=safety`, the subject data of `tabsummary` |
| `.groups("visit")` | `tr.Report(data, sections="visit")` |
| `.groups("visit", display="column")` | `.section_headings("column")` |
| `.groups(blank_line=)` | `.blank_lines(after="visit")` |
| `.split_by("sex", label="Sex: {sex}")` | `tr.Report(data, pages="sex")` |
| `.style(columns="term", indent_by="level")` | `tr.Report(data, indent="level")` |
| `.style(rows=, columns=, bold=True)` | `.cells(rows=, columns=, bold=True)` |
| `.style(cells=lambda df: df[visits] >= 160)` | `.cells(columns=visits, when=">=160")` |
| `.style(format=".1f")` | `.precision(".1f")` |
| `.style(part="title")` | `.title(bold=False)`: each part has its own step |
| `.style(border_top=)`, `.page(lines=)` | `.borders()` |
| `.footnote("Text.")` | `.add_footnote("Text.")` |
| `.page(page_header={"right": "Page {page} of {npages}"})` | `.page_header(right="Page {page} of {pages}")` |
| `.page(font="Arial", font_size=8)` | `.theme(tr.Theme().font("Arial"))`, `.page(fontsize=8)` |
| `.page(keep_together="soc")`, `.page(panels=)` | `.page_breaks(keep_together=True)`, `.page_breaks(column_groups=)` |
| `.page(repeat_groups="(cont.)")`, `.page(empty_text=)` | `.texts({"(continued)": "(cont.)", "No data": "No events"})` |
| `.pipe(tr.journal)` | `.theme("journal")` |
| `tr.figure(plot)` | `tr.Report(plot)` |
| `tr.save([a, b], "all.pdf")` | `tr.Report([a, b]).save("all.pdf")` |

These have no new name, because the theme decides or because hardly any table needs them: stripes, row height, padding,
`spacing=`, `rows_per_page=`, `keep_rows=`, `align_by=`, `.view()`, `.to_docx()`, notes on a page of their own and hanging
notes.

### What is new

- **One look for all tables.** [`tr.Theme()`](reference/own_theme.md) holds the font, the lines and the paper of your
  study. `"clinical"` and `"journal"` come with the package.
- **Numbers of subjects that nobody types.** `n=safety` counts them from the subject data, again for each page. [All the
  ways](guide/headings.md#the-number-of-subjects).
- **Cells by their own number.** `.cells(when=">=160")`, `when="zero"` and `when="missing"`. A table of `tabsummary` knows
  the numbers behind its cells: `when={"percent": ">=20"}`.
- **Halves are rounded away from zero, as in SAS**: `.precision(".2f")` prints 0.125 as 0.13. Before, it was 0.12.
- **Decimals for each laboratory test**: `.precision(".1f", rows={"PARAMCD": "ALB"})`.
- **Abbreviations in one line**, from A to Z: `.add_footnote({"SD": "standard deviation"})`.
- **A table that is too wide goes on on the next page**, with its row labels repeated. Before, it ran over the edge of the
  paper.
- **An empty line between blocks of indented rows.** [How to change it](guide/groups.md#empty-lines).
- **One file for each page value**: `.save("ae_{SEX}.docx")`. In Excel each page value has a sheet.
- **Steps for a list.** `tr.Report([a, b]).page_header(...)` is for all tables that do not say it themselves.
- **The way to `great_tables`**: [`.to_great_tables()`](reference/to_great_tables.md).
- **The numbers behind the cells in a file of their own**, with `.save("t.docx", data=True)`, for a table of `tabsummary`.
- **HTML text of another package**: [`tr.html()`](reference/html.md).
- **A page of a PDF never starts with an empty line.**
- **A font that this computer does not have is an error** with the right names. Before, a Word file was written with a
  name that nobody could see.

### Files

- **A table in Excel.** `.save("table-1.xlsx")` writes the whole table with its titles, headings, lines, colours and
  footnotes. A single number is a number for Excel and looks as it was printed.
- **A table as a picture.** `.save("table-1.png")` writes the whole table as one picture without the paper around it. It
  needs the package `pypdfium2`.
- **PDF, Word and RTF files end their pages at the same row**, with any font, and every page ends with the bottom line of
  the table.
- **Plots in a PDF are sharp at any size.** A plot of matplotlib, seaborn or plotnine is drawn as lines and letters. A plot
  with more than 40,000 shapes stays a picture with 300 dots per inch.
- **Any font of your computer.** A PDF holds the font. For a Word file you get a warning, because a reader without the
  font sees another one. [How to do it](guide/files.md#use-another-font).
- **Word tables have an alternative text.** Programs that read a page aloud say the title of the table.
- **The printed values as data.** `report.frame` is a data frame with what is printed. [How to check a table with
  it](guide/files.md#the-printed-values-to-check-the-table).

### Screens and help

- **A terminal shows the table.** [An example](guide/notebooks.md#in-a-terminal).
- **A long table does not fill the notebook.** Jupyter and marimo show a table with more than 100
  rows 50 at a time. [How it works](guide/notebooks.md#a-long-table).
- **An example in the help of every step.** `help(tr.Report.title)`, or the mouse on the name in an editor, shows a
  complete program with its output.
- **A skill for AI assistants**, and [llms.txt](https://vthanik.github.io/tabreport/llms.txt) with all pages in one list.
  [How to install it, with prompts to copy](skill.md).
- **Results of other packages.** `tr.Report()` takes any object that has a method `__tabreport__()`. [For authors of
  other packages](reference/report.md#for-authors-of-other-packages).
- **A 0 from a SAS transport file prints as 0.** `pandas.read_sas()` reads a 0 in an XPT file
  as `5.397605346934028e-79`.
