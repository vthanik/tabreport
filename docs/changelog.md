# Changes

What is new in the version that you install from GitHub. The newest change is at the top.

## Version 0.1.0 (not finished yet)

- **`.section("Sex: Female")` prints the line of a section** for a table that you made for one value. It stands where
  `.split_by()` prints it: at the left, with a blank line above and below. `.split_by()` needs the column in the data, which
  a table of `tabsummary` no longer has.
- **Excel is a file like the others.** `.save("table-1.xlsx")` works without installing another package, and each example
  has an Excel file to download.
- **Arial in a PDF is always the right Arial.** When your program had registered another version of the font with
  `reportlab`, the PDF took the widths of that one, and lines started in the wrong place.
- **Plots in a PDF are sharp at any size.** A plot of matplotlib, seaborn or plotnine is drawn as lines and letters,
  not as a picture, so you can enlarge it, search its texts and copy them. A plot with more than 40,000 shapes, such
  as a map with many points, stays a picture with 300 dots per inch.
- **A plot of another package can draw itself in the size of the page**, so its letters keep their size also beside a
  table. The figures of `tabsummary` do.
- **`.style("dark")` says what to write.** `.style()` needs the names of its settings, and the look of a figure belongs to
  the figure.
- **A table in Excel.** `.save("table-1.xlsx")` writes the whole table on one sheet, with its titles, headings,
  lines, colours and notes. A single number is a number for Excel and looks as it was printed. `tr.save([a, b],
  "all.xlsx")` makes one sheet for each report.
- **An example in the help of every function.** `help(tr.Report.title)`, or the mouse on the name in an editor, shows a
  complete program with its output.
- **All pages in one list for AI assistants**: [llms.txt](https://vthanik.github.io/tabreport/llms.txt).
- **A picture shows all columns of a wide table.** A table wider than the page was cut at the edge of the paper.
- **A note that starts with a long word, such as a web address, does not hang.** With `hanging=True`, its other
  lines had room for one letter only.
- **A table as a picture.** `.save("table-1.png")` writes the whole table as one picture with 300 dots per inch,
  without the paper around it. It needs the package `pypdfium2`.
- **The second line of a note starts under its text** with `.style(part="footnote", hanging=True)`. The mark, or a
  word such as `Note:`, then stands alone at the left.
- **Word tables have an alternative text.** Programs that read a page aloud say the title of the table.
- **Letters of China, Japan and Korea in a PDF.** The page on limits said that they do not work. They do, on a Mac
  without a setting, and elsewhere with a font that has them.
- **Every page of a long table ends with the bottom line.** It was only below the last row, so the pages before
  had no line at the end. This is so in PDF, Word and RTF files, also where Word itself ends the page.
- **PDF, Word and RTF files end their pages at the same row.** Rows in PDF and RTF were 1.6 pt higher than in
  Word, so a table that filled one page in Word needed two in the PDF. Now a row is as high as its text in all
  three. For more space between the rows, use `.page(row_height=12)`.
- **The same with padding.** With `padding=` or `row_height=`, the three files could still end their pages at
  different rows. The space above and below one cell now counts for its whole row in the PDF, as in Word, and a
  row height includes the padding in all three.
- **The same with lines.** Word makes a table higher by the width of each line, and the PDF did not. With a line
  below every row, or thick lines, the PDF put more rows on a page than Word.
- **No empty line between the notes and the line above them.** Word and RTF files had one with
  `.style(part="footnote", border_top="1pt solid")`.
- **A row stays on one page in RTF.** A row with several lines could start on one page and end on the next.
- **RTF breaks lines where Word and PDF files do.** Word squeezed the spaces and put one word more on a line.
- **The same with any font.** In a PDF, a font other than Courier New, Arial or Times New Roman had rows that were
  too low: with Verdana, 29 rows stood on a page that has 22 in Word.
- **No empty last page in RTF.** A table that filled its last page exactly could get one.
- **No empty last page in Word.** A table that filled the page exactly got one, because Word wants a line after
  a table. That line is now 1 pt high.
- **Word no longer breaks a short word in the middle.** Beside a column of long text, "Treatment" became
  "Treatmen" and "t". Each column now gets 1 pt more than its longest word.
- **"Abbreviation:" for a single one.** `tr.one_page()` joins lines that start with `Abbreviation:` and
  `Abbreviations:`, and writes the singular if only one entry is left.
- **A page on [installation](guide/install.md)**: Windows, uv, Jupyter, how to update, and what to do if it fails.
- **A skill for AI assistants.** Claude Code, Codex, Cursor and others can learn how to use the package. [How to
  install it, with prompts to copy](skill.md).
- **Printed pages of all ways to repeat.** [Page layout](guide/pages.md) now shows a repeated heading with your
  own words, `repeat_groups="(cont.)"`, and two repeated columns, `repeat_columns=`.
- `.page(keep_together=True)` works for a table of `tabsummary` that has its classes in one column. It was an error,
  although such a table keeps its classes together already.
- The menu of the examples has short names: "By severity" below "Adverse events". The full title is on the page.
  A small T, F or L in a box before each name says table, figure or listing.
- **A clear error of `.split_by()` for a table of `tabsummary`.** Such a table no longer has the columns of
  your data. The error now says what to do: make one table for each value, and save them in one file.
- **Any font of your computer.** `.page(font="Calibri")` and `.style(font=)` take every font by the name
  that it has in Word, not only Courier New, Arial and Times New Roman. A PDF holds the font. For a Word file
  you get a warning, because a reader without the font sees another one. An RTF file always has one of the
  three fonts, the closest one. [How to do it](guide/files.md#use-another-font).
- **A heading is repeated on the next page after an empty line too.** With `.page(repeat_groups=True)`, the
  heading was missing if the page ended at an empty line inside its block.
- **Insert a final table into your own Word document.** `report.to_docx(document, at="[Table 1]")`
  puts a table or a figure where the mark stands. The document is one that you opened with `python-docx`.
  [How to do it](guide/files.md#insert-final-tables-into-your-own-word-document).
- **Keep a finished figure in a file.** `pickle` could store a report with a table, but stopped at a figure
  of `tabsummary`. Now it stores both. [How to do it](guide/files.md#keep-a-finished-report-for-later).
- **`.show_n()` prints the numbers of subjects.** It was `.big_n()`. `.split_by(show_n=)` has the same new
  name. [An example](reference/show_n.md).
- **9 points in files, 10 points on a screen.** Before, both had 10 points. PDF, Word and RTF now hold
  more on a page. Page breaks of your files can move. `.page(font_size=10)` gives the old size.
  [Fonts](guide/files.md#fonts).
- **The system font on a screen.** A notebook and an HTML file show San Francisco on a Mac, Segoe UI on
  Windows and a font such as Ubuntu on Linux. Before, it was Courier New. PDF, Word and RTF keep Courier New.
  `.page(font="Courier New")` sets it for a screen too.
- **Numbers stand exactly below each other on a screen.** In the font of the computer, the first numbers of a
  column were up to 1.2 pixels apart, and more in cells with a `%` sign. Now it is at most 0.3 pixels in
  San Francisco.
- **A subtitle in the journal layout.** `tr.journal` prints the first title line in bold and the lines
  below it in normal type. Before, all lines were bold. [An example](guide/notes.md#a-subtitle).
- **Bookmarks in a PDF of several tables.** `tr.save([demo, vitals], "all.pdf")` lists each table
  beside the pages, with its titles. A click opens the table and keeps the zoom.
- **`1 (100)` stands below `1 (50.0)` in fonts such as Inter and Calibri.** It stood up to 1.6 points too far
  left. Courier New, Arial and Times New Roman were right before.
- **A PDF on a Mac without Courier New.** It takes Courier. Before, it stopped with an error. The same is
  true for Helvetica instead of Arial, and Times instead of Times New Roman.
- **More free fonts for a PDF on Linux.** Cousine, Arimo and Tinos are found too, as the Liberation
  fonts are. They have the widths of Courier New, Arial and Times New Roman. [Which font replaces
  which](guide/files.md#on-linux).
- **Values are centered in Arial and Times New Roman.** `75.2 (8.59)` above `120 [107, 138]` was lined
  up on its first number in every font, which looked crooked outside Courier New. This applies to the
  columns in `.show_n()` and to the tables of `tabsummary`. `.style(align="auto")` does the same for
  other columns, and `align="decimal"` lines the numbers up in every font. [How it
  works](guide/columns.md#center-the-values-in-arial-and-other-fonts).
- **A figure and a table on one page.** `tr.one_page([figure, table])` prints them below each other,
  and `tr.one_page([[figure, table]])` beside each other. They share one title and one set of
  footnotes. The figure gets smaller to leave room for the table. [An
  example](examples/figure-with-table.md) and [how it
  works](guide/figures.md#a-figure-and-a-table-on-one-page).
- **The mark in front of a footnote is raised**, as it is in the table. Before, it was printed as a
  plain `a`, which looked like the first word of the note.
- **Footnotes directly below the table.** `.page(footnote_place="table")` prints them below the last
  row in PDF, Word and RTF files. `"page"`, the default, keeps them at the bottom of the page. [An
  example](guide/notes.md#notes-directly-below-a-short-table).
- **A footnote can come first or last.** `.footnote("Source: ADSL.", position="first")` prints it above
  all others, and `position="last"` below all others, also below those with a mark. [An
  example](reference/footnote.md#choose-the-order).
- **The brackets of a column stand in one place.** `2 ( 2.8)` in one group and `2 (2.8)` in the
  next one were in the same column, because each group was lined up alone. Now all groups share
  one place. A group whose first numbers have other decimals, such as another laboratory test, still
  lines up by itself. [How it works](guide/columns.md#line-up-the-decimal-points).
- **Column labels use the room of the page.** A long label above a narrow column broke into its
  single words. Now it has two lines if there is room, and no more than four if other text can
  wrap instead. A label that you break yourself keeps your lines. [How widths
  work](guide/columns.md#widths).
- **A time stays beside its date.** In a table that is a little too wide, `2026-04-07 13:05` was
  printed on two lines, because every text column gave up some of its width. Now other text is
  wrapped first.
- **An empty line below the column labels.** `.page(spacing={"header": (0, 1)})` adds it, on every
  page.
- **`tr.save(report, "a.pdf")` works for one report too.** Before, it needed a list.
- **Figures in a list keep their notes.** `tr.figure([figure])` lost the footnotes that a figure of
  `tabsummary` brings, and printed them only without the list. In a list of several figures,
  each page now has the notes of its own figure. [An
  example](reference/figure.md#place-several-plots-under-one-title).
- **The line below a column label can be a text without a number.** `.show_n(..., text="n (%)")`
  was an error. A wrong word in curly brackets, such as `{N}`, still is one.
- **A row can have its own side in a column that lines up its numbers.** With `align="center"` or
  `align="left"` for one row, that row now stands where you put it. Before, it got the spaces of the
  numbers and stood beside the middle.
- **A rewritten API reference.** Each parameter lists its type (`str`, `list[str]`, `dict`), its
  choices and its default. Each page says what is returned and when an error is raised, and has an
  example for the important parameters. [Errors and warnings](reference/errors.md) have a page too.
  No code has to change.
- **A terminal shows the table.** `report` in `python` or `ipython`, and `print(report)` in a script,
  give the title, the table and the notes as text. Before, you saw only the number of rows and
  columns. [An example](guide/notebooks.md#in-a-terminal).
- **Every option you leave out is `None`.** `None` means: leave it as it is. To take something away,
  write `"none"` for a border, a line or stripes, and `{}` for the page header and footer. The
  [API reference](reference/index.md) now shows each function as Python has it, with types, defaults
  and a link to its code.
- **A website that is easier to read.** The examples follow the order of a study report. The
  [API reference](reference/index.md) has a box for each group and the full name of each function,
  such as `tabreport.Report.page`. [How to add a blank line](guide/groups.md#add-a-blank-line)
  has its own part in the guide.
- **Smaller page buttons in a notebook.** They were larger than the text of the table.
- **No gap inside a name such as `Week 8`.** In a column that lines up its numbers, `Week 8` was
  printed as `Week  8` above `Week 12`. A number behind a word now stays with its word.
- **Panels on the screen too.** With `.page(panels=2)`, notebooks and web pages show the two
  parts below each other, as in the file. Before, they showed one table and said that it is too
  wide for the page. A Markdown file is still one table, and no longer says so.
- **`lines="grid"` draws no line above the notes.** That line stood alone at the bottom of the
  page. `.page(lines={"footnote": "0.5pt"})` brings it back.
- **A thick line beside a column breaks no number on the screen.** `217 (85.4)` could stand on
  two lines beside a double line.
- **The name of a group in every row, and empty lines where you want them.**
  `.groups("param", "visit", display="repeat")` prints the names in every row.
  `blank_line="param"` puts an empty line only between two tests, not between two visits. [All
  ways to show groups](guide/groups.md).
- **A new page of a listing starts with the names.** With `display="column"`, a page that began
  inside a group did not say which one. In PDF and notebooks it now does.
- **A gap between two headings in Word and RTF.** The line below a heading over several columns
  ran into the line of the next heading. It now ends where the columns of the heading end, as in
  PDF and HTML.
- **Say which rows line up together.** `.style(columns="placebo", align_by="kind")` takes a
  column of your data. Rows with the same word in it line up, so that a row with a mean and a row
  with a range do not push each other apart. [How it
  works](guide/columns.md#line-up-the-decimal-points).
- **No gap before a closing bracket.** Next to `12 (62.5)`, a full count was printed as
  `24 (100  )`. It is now `24 (100)`, and the space stands behind the bracket.
- **A long table does not fill the notebook.** Jupyter and marimo show a table with more than 100
  rows 50 at a time, with buttons to turn the pages. `.view(rows=30)` changes the number, and
  `.view(rows="all")` shows the whole table. Files do not change. [How it
  works](guide/notebooks.md#a-long-table).
- **The heading of a group stands again on the next page.** If a page of a PDF ends inside a
  group, the next page starts with the heading and `(continued)`. `.page(repeat_groups=False)`
  stops this, and `repeat_groups="(cont.)"` changes the words. [How it
  works](guide/pages.md#the-heading-of-a-group-on-the-next-page).
- **The printed values as data.** `report.frame` is a data frame with what is printed, and
  `.save("t.rtf", data=True)` writes it to `t.csv`. [How to check a table with
  it](guide/files.md#the-printed-values-to-check-the-table).
- **Results of other packages.** `tr.Report()` and `tr.figure()` take any object that has a
  method `__tabreport__()`. The method can also give a finished report. [For authors of
  other packages](reference/report.md#for-authors-of-other-packages).
- **Tables look right in marimo.** Inside `mo.md()`, column labels were white on white in a
  dark notebook, and the table stood on the left. [How to use it](guide/notebooks.md#in-marimo).
- **A 0 from a SAS transport file prints as 0.** `pandas.read_sas()` reads a 0 in an XPT file
  as `5.397605346934028e-79`. Every number that is nearer to 0 than `1e-70` is now 0: in the
  cells, before `format=`, and in the conditions of `rows=` and `cells=`.
- **A half goes up in the example data.** 6 of 96 is now `6 (6.3)` and not `6 (6.2)`, as SAS
  prints it. This changes 6 values in `tr.data` and 4 in the examples of this site.
