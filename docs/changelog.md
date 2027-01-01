# Changes

What the version on GitHub can do. The newest change is at the top.

## Version 0.1.0 (not finished yet)

### Tables and pages

- **Titles as in an article.** With `.theme("journal")`, `.title("Table 1", "Baseline characteristics")` prints one line with
  only the number in bold, and a figure has its title below. [The look of a journal
  article](guide/house-style.md#the-look-of-a-journal-article).
- **Numbers and notes as in an article.** With `.theme("journal")` the brackets of `162 (16.2)` and `1016 (47.8)` stand
  below each other, and the notes stand directly below the table.
- **LaTeX for an article**: `report.save("table1.tex")` writes the table with its titles, indents and notes, ready for
  `\input{table1.tex}`. [LaTeX](guide/great-tables.md#latex-for-an-article).
- **A figure stands directly below its title**, also on a portrait page. The notes stay at the bottom of
  the page.
- **Words for a page without data, also in the middle of the page.** [`.no_data()`](reference/no_data.md) prints your words
  below the headings or, with `valign="middle"`, in the middle of the page of a PDF, Word or RTF file.
  `column_headings=False` leaves out the headings and the lines. Only pages without any row change.
- **The same words as in [`tabsummary`](https://github.com/vthanik/tabsummary) and in its figures.** Each part of a table
  has its own step, for example [`.column_headings()`](reference/column_headings.md) and
  [`.add_footnote()`](reference/add_footnote.md). If you type another word, the error shows the line to write.
- **One look for all tables.** [`tr.Theme()`](reference/own_theme.md) holds the font, the lines and the paper of your
  study. `"clinical"` and `"journal"` come with the package.
- **Numbers of subjects that nobody types.** `n=safety` counts them from the subject data, again for each page. [All the
  ways](guide/headings.md#the-number-of-subjects).
- **Cells by their own number.** `.cells(when=">=160")`, `when="zero"` and `when="missing"`. A table of `tabsummary` knows
  the numbers behind its cells: `when={"percent": ">=20"}`.
- **Halves are rounded away from zero, as in SAS**: `.precision(".2f")` prints 0.125 as 0.13.
- **A decimal comma**: [`.texts(decimal_mark=",")`](reference/texts.md#a-decimal-comma) prints 1,5 and not 1.5. Texts in
  your data stay, and Excel still gets numbers.
- **Decimals for each laboratory test**: `.precision(".1f", rows={"PARAMCD": "ALB"})`.
- **Abbreviations in one line**, from A to Z: `.add_footnote({"SD": "standard deviation"})`.
- **A table that is too wide goes on on the next page**, with its row labels repeated.
- **A long link does not push the other columns off the page.** A word that has no room on a whole page goes on in the
  next line.
- **Capitals do not count** where a step takes one of a few words: `.page(size="A4")` and `.theme("Journal")` work.
- **The mark of a footnote stands directly behind its number**, and the numbers stay below each other.
- **The rows of a section are printed together**, also if they stand in several places in the data.
- **Notes stand below the table.** They begin at its left edge, also if the table is narrow and centred on the page.
- **Titles and the label of a page use the free width of the page**, also above a narrow table. A title in the middle
  stands in the middle of the page, and one at the left begins where the table does.
- **An empty line between blocks of indented rows.** [How to change it](guide/groups.md#empty-lines).
- **One file for each page value**: `.save("ae_{SEX}.docx")`. In Excel each page value has a sheet.
- **Steps for a list.** `tr.Report([a, b]).page_header(...)` is for all tables that do not say it themselves.
- **The way to `great_tables`**: [`.to_great_tables()`](reference/to_great_tables.md).
- **The numbers behind the cells in a file of their own**, with `.save("t.docx", data=True)`, for a table of `tabsummary`.
- **HTML text of another package**: [`tr.html()`](reference/html.md).
- **A page of a PDF never starts with an empty line.**
- **A font that this computer does not have is an error** that shows the right names.

### Files

- **A table in Excel.** `.save("table-1.xlsx")` writes the whole table with its titles, headings, lines, colours and
  footnotes. A single number is a number for Excel and looks as it was printed, also `1,234.50`.
- **Each page value is a table of its own in Markdown**, with its label above it.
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
- **The title of a figure can name its page value.** A figure of `tabsummary` with `pages="sex"` gives one page for each
  sex, and `.title("Age, {sex}")` of the report prints "Age, F" above the first one.
  A title of the report takes the place of the figure's own title, on every page. In
  [`tr.one_page()`](reference/one_page.md), the title and the footnotes of a part can name its value too.
- **A 0 from a SAS transport file prints as 0.** `pandas.read_sas()` reads a 0 in an XPT file
  as `5.397605346934028e-79`.
