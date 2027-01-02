# Files

`.save()` writes one or more files. The end of the name decides the kind of file.

```{.python .skip}
report.save("t_14_1_1.pdf", "t_14_1_1.docx", "t_14_1_1.rtf", "t_14_1_1.xlsx")
```

| File | What you get | Good for |
|---|---|---|
| `.pdf` | Finished pages, with the fonts inside the file | Reading, printing, sending |
| `.docx` | A real Word table that you can edit | Reports and articles |
| `.rtf` | The same for programs that ask for RTF | Submissions, joining many tables |
| `.xlsx` | An Excel sheet with the whole table | Calculating with the numbers, sending to people who work in Excel |
| `.md` | The words of the table, without colours and fonts | GitHub, notes |
| `.html` | One long table without pages | Web pages, e-mail |
| `.tex` | The table for an article in LaTeX, see [LaTeX for an article](great-tables.md#latex-for-an-article) | Journals that take LaTeX |
| `.png` | One picture of the whole table, without the paper around it | Slides, posters, chats |

!!! tip "Your old files are safe"

    All files are made before the first one is written. If something goes wrong while they are
    made, your old files stay as they are.

## A table in Excel

A name that ends in `.xlsx` gives an Excel file:

```{.python .skip}
report.save("table-1.xlsx")
```

The sheet looks like the table on paper: titles, headers over several columns, lines, colours, indented rows
and footnotes.

| In the table | In Excel |
|---|---|
| `75.0`, a single number | The number 75, shown as `75.0`. You can add and sort such cells |
| `1,234.50` | The number 1234.5, shown as `1,234.50` |
| `12 (34.5)`, `<0.001`, `001`, `1,234`, `1-2` | Text, exactly as printed. Excel does not turn it into a date or another number |
| `=A1+1` | Text too. The file has no formulas |
| Page header and footer | Only on the printed page, with the page numbers |
| A page for each value, from `pages=` | One sheet for each value, called `Table 14.1.2 F` if the title begins with a number such as "Table 14.1.2", "Table 14.1.2 A" or "Tabelle 14.1.2" |

- A long or wide table is one table. The pages of the PDF do not count here.
- If the table has more than 30 rows, the column headers stay in view while you scroll.
- The sheet has the paper size and margins of the report. When you print it, it is as wide as one page.
- A column of numbers that you print with `.precision(",.0f")` stays a column of numbers, so `1,234` is the number 1234.
- In a column of text, `1,234` can be a bit more than 1, as some countries write it. It is a number only if the column also
  has a value such as `1,234.50` or `1,234,567`, which shows that the comma parts the thousands.
- Excel keeps 15 digits of a number, so a longer one is text.
- Excel shows a number with the decimal mark of your computer, so `75.0` can read `75,0`.

Several reports become several sheets of one file. Each sheet has the name of its first title:

```{.python .skip}
tr.Report([demographics, adverse_events, vital_signs]).save("all.xlsx")
```

With [`tr.one_page()`](figures.md#a-figure-and-a-table-on-one-page), each part of the page is a sheet of its own, with
the titles and footnotes of the page.

## A table as a picture

A name that ends in `.png` gives a picture that you can put on a slide. It needs one more package:

```bash
pip install pypdfium2
```

```{.python .skip}
report.save("table-1.png")
```

- The picture has 300 dots per inch, or as many as you say with `dpi=`. The letters are as large as in the PDF.
- The footnotes stand directly below the table. A long table is one long picture. The page header, the page
  footer and page numbers are left out.
- A table that is wider than the page is one wide picture.
- With `pages=`, the tables of all values stand below each other.
- A picture can be 100 inches (2.5 m) high and wide. A longer table is an error: use a PDF for it, or fewer
  rows. For a wider one, show fewer columns.

## The printed values, to check the table

A second programmer often makes the same numbers again, and compares them with the table. For
that, they need the printed values as data, and not as a page. `.frame` gives them:

```python
import tabreport as tr

demo = tr.data.demographics()

report = (
    tr.Report(
        demo,
        row_labels="stat_label",
        row_groups="variable",
        columns=["placebo", "drug_50"],
    )
    .column_headers(
        {"placebo": "Placebo", "drug_50": "Drug 50"}, n={"Placebo": 86, "Drug 50": 96}
    )
    .row_labels(header="Statistic")
)
print(report.frame.head(4))
```

It has one row for each row of the table, and every value is text, as it stands on the page:
after `.precision()`, `.cells(text=)` and the choice of columns. Good to know:

- The names of the columns are the printed headers. A header over several columns stands before them:
  `Active drug | 50 mg`. If two labels are the same, the second one ends with `(2)`.
- The name of a row group is a row of its own, with its text in the first column. The value of a page from `pages=` is
  one too.
- Empty lines, titles, footnotes and their marks are left out. So are the spaces that put
  the decimal points below each other.
- You get the kind of data frame that you gave: pandas or Polars. It works for a
  `great_tables` table too.

`data=True` writes the same values to a CSV file beside the table:

```{.python .skip}
report.save("out/t_14_1_1.rtf", "out/t_14_1_1.pdf", data=True)
```

This makes one more file, `out/t_14_1_1.csv`. The default, `data=False`, makes no such file. Name
a file to put the values in another place, or to get another kind:

```{.python .skip}
report.save("out/t_14_1_1.rtf", data="qc/t_14_1_1.parquet")
```

| The name in `data=` ends in | What you get |
|---|---|
| `.csv`, for example `"qc/t.csv"` | text with commas, which every program can read |
| `.json`, for example `"qc/t.json"` | a list with one entry for each row |
| `.parquet`, for example `"qc/t.parquet"` | a file that keeps the kind of each column. With pandas, it needs `pyarrow` |

!!! note "Values such as 1-2 and 001 in Excel"

    In the CSV file every text stands in quotes, so 1-2 and 001 are in it as they were printed.
    With a double click, Excel still turns 1-2 into a date and 001 into 1. In Excel, use
    **Data > From Text/CSV**, and choose **Do not detect data types**.

A table of `tabsummary` also knows the numbers behind its cells, before they were rounded. `data=True` writes them to a
second file, `out/t_14_1_1-numbers.csv`, with one row for each number.
The columns `row`, `column` and `statistic` name it. A row also names the rows above it, for example
`Age > Mean (SD)`, so you can merge the file with your own calculation.

A plot has no printed values, so there `data=` is an error.

## From a web app

Write to memory and name the format:

```python
import io

import tabreport as tr

buffer = io.BytesIO()
tr.Report(tr.data.demographics()).save(buffer, format="pdf")

print(len(buffer.getvalue()) > 1000, buffer.getvalue()[:5])
```

=== "Flask"

    ```{.python .skip}
    @app.get("/table.pdf")
    def table():
        buffer = io.BytesIO()
        report.save(buffer, format="pdf")
        buffer.seek(0)
        return send_file(buffer, mimetype="application/pdf")
    ```

=== "Streamlit"

    ```{.python .skip}
    buffer = io.BytesIO()
    report.save(buffer, format="pdf")
    st.download_button("Download", buffer.getvalue(), "table.pdf")
    ```

## Many tables

Give the tables of a study their names in a dictionary. `{name}` in the name of a file writes one file for each table, and
a name without it puts all tables into one file:

```{.python .skip}
(
    tr.Report({"t_14_1_1": demographics, "t_14_3_1": adverse_events})
    .theme(ours)
    .save("out/{name}.pdf", "out/{name}.docx", "out/all.pdf")
)
```

This writes five files: `t_14_1_1.pdf`, `t_14_1_1.docx`, `t_14_3_1.pdf`, `t_14_3_1.docx` and `all.pdf`. Each name is typed
once. A step, such as `.theme()`, is for every table that does not say it itself.

All tables are made before the first file is written. If one of them fails, no file is written, so old and new files never
stand side by side. The message lists every table that failed, and why:

```python
study = {
    "t_14_1_1": tr.Report(demo, row_labels="stat_label"),
    "t_14_1_2": tr.Report(demo, row_labels="stat_label").cells(rows="Mode", bold=True),
}
```

```{.python .error}
tr.Report(study).save("{name}.pdf", "all.pdf")
```

If one file cannot be replaced, for example because it is open in Word, all others keep their old content too. The message
names the file: close it and run the program again.

Some names stop before any file is written. The message shows a name that works:

- A name that Windows refuses, such as `CON` or `t:1`, also on a Mac. So the program runs on every computer.
- Two names that differ only in capital letters, such as `all.pdf` and `ALL.pdf`. On Windows and on a Mac they are one
  file, and one table would be lost.

`{name}` is always the name in the dictionary, also if a table has a page column called `name`.

With `data="qc/{name}.csv"`, the [printed values](#the-printed-values-to-check-the-table) get the same names.

A list puts tables and [figures](figures.md) into **one** file:

```{.python .skip}
(
    tr.Report([demographics, adverse_events, vital_signs])
    .page_header(left="Study ABC-123", right="Page {page} of {pages}")
    .save("all.docx", "all.pdf")
)
```

Each table starts on a new page and keeps its own paper, titles and footnotes. A step after the list is for every table
that does not say it itself. The page numbers go on from table to table. The PDF has a bookmark for each table, made
from its titles, so a reader can click from table to table.

With `data=True`, each table gets a CSV file with its place in the list: `all-1.csv`,
`all-2.csv` and `all-3.csv`. A plot in the list has none.

To put several of them on the **same** page, use
[`tr.one_page()`](figures.md#a-figure-and-a-table-on-one-page).

## One file for each value

A name with a page column in curly brackets writes one file for each value of `pages=`:

```{.python .skip}
tr.Report(data, row_labels="term", pages="SEX").save("ae_{SEX}.docx")
```

This writes `ae_F.docx` and `ae_M.docx`. The page numbers start again in each file. Two values that would give the same
name are an error.

## A list of tables in Word

Every title in a Word or RTF file has a hidden mark, and Word can make a list of tables with page numbers from these marks:

1. Open the file in Word and click where the list should stand, for example on an empty page at the start.
2. Choose **References > Insert Table of Figures > Options**.
3. Tick **Table entry fields**. As **Table identifier** choose `T` for the tables or `F` for the figures.

You can also type it: press Ctrl+F9, write `TOC \h \z \f T` between the curly brackets, and press F9.

- All lines of a title are one entry: `Table 14.1.1, Demographics, Safety Population`.
- A table with several pages is one entry. Two tables with the same title are two entries.
- With `pages=`, a title with the value, such as `Sex: {sex}`, gives one entry for each value.
- A report without a title is not in the list. Nor is a figure in the theme `"journal"`, where the title stands below the
  figure.

## A table in your own Word document

Save the table as a Word file and open it. Select the table, copy it, and paste it into your document with
**Keep Source Formatting**. It stays a real Word table that you can edit.

## Fonts

Font and size depend on where you read the table:

| Where | Font | Size |
|---|---|---|
| PDF, Word, RTF, Excel | Courier New | 9 points |
| Notebook, HTML | The system font of the computer | 10 points |
| Everywhere with [`.theme("journal")`](house-style.md) | Times New Roman | 10 points |

The system font is the one that the menus of your computer have: San Francisco on a Mac, Segoe UI on
Windows, and for example Ubuntu, Cantarell or Noto Sans on Linux. The numbers of a column stand below
each other in all of them.

To choose another font, use a [theme](house-style.md#your-own-theme). Your choice then counts
everywhere, in files and on a screen:

```{.python .skip}
report.theme(tr.Theme().font("Arial", fontsize=8))
```

To change only the size, write `.page(fontsize=8)`.

For files that go to a health authority, the [ICH specification for submission
formats](https://admin.ich.org/sites/default/files/inline-files/Specification_for_Submission_Formats_for_eCTD_v1_2.pdf)
prefers Times New Roman, Arial and Courier New. It accepts 9 to 10 points in tables and asks that the
PDF holds its fonts. Every PDF from this package does.

| File | Where the font comes from |
|---|---|
| Word | The file only names the font. The computer that opens the file needs it. |
| RTF | The same, but always Courier New, Arial or Times New Roman. |
| PDF | The font of your computer is put into the file. The reader needs nothing. |

Every Mac and Windows computer has the three fonts. If Courier New is missing on a Mac, a PDF takes Courier.

### Use another font

Write the name that the font has in Word, for example the font of your company:

```{.python .skip}
report.theme(tr.Theme().font("Calibri"))
```

- Your computer needs the font, as a `.ttf` or `.ttc` file. If it is not there, the program stops with
  a message.
- **PDF:** the reader needs nothing.
- **Word:** a reader without the font sees another one, and lines and pages can break at other places. You get
  a warning, because the file only holds the name of the font. For a file that goes to other people, one
  of the three fonts above is safer.
- **RTF:** the file has only the three fonts above. Another font becomes the one of the same kind: Calibri
  becomes Arial, Georgia becomes Times New Roman, and Menlo becomes Courier New. A font that does not say
  its kind becomes Arial.
- **Notebook and HTML:** a reader without the font sees a similar one.

In some fonts, such as Inter and Georgia, a `1` is narrower than an `8`. In a PDF and on a screen all digits get the
same width, so numbers line up. A Word file cannot do this, and numbers there stand slightly beside each other.

### On Linux

Linux often has none of them. Install a free set with the same widths, so that every line breaks at
the same place:

```bash
apt install fonts-liberation
```

| Instead of | A free font with the same widths |
|---|---|
| Courier New | Liberation Mono or Cousine |
| Arial | Liberation Sans or Arimo |
| Times New Roman | Liberation Serif or Tinos |

Many Linux computers have Nimbus Mono instead. Word files and the screen can use it. A PDF cannot,
because Linux has it only as an `.otf` file, so install the Liberation fonts for a PDF.

You change nothing in your code: "Courier New" finds the free font. If there is none, the
PDF stops with a message that says what to install. Word and RTF files are written without any font.
