# Files

`.save()` writes one or more files. The end of the name decides the kind of file.

```{.python .skip}
report.save("t_14_1_1.pdf", "t_14_1_1.docx", "t_14_1_1.rtf")
```

| File | What you get | Good for |
|---|---|---|
| `.pdf` | Finished pages, with the fonts inside the file | Reading, printing, sending |
| `.docx` | A real Word table that you can edit | Reports and articles |
| `.rtf` | The same for programs that ask for RTF | Submissions, joining many tables |
| `.xlsx` | One Excel sheet with the whole table | Calculating with the numbers, sending to people who work in Excel |
| `.md` | The words of the table, without colours and fonts | GitHub, notes |
| `.html` | One long table without pages | Web pages, e-mail |
| `.png` | One picture of the whole table, without the paper around it | Slides, posters, chats |

!!! tip "Your old files are safe"

    All files are made before the first one is written. If something goes wrong while they are
    made, your old files stay as they are.

## A table in Excel

A name that ends in `.xlsx` gives an Excel file. It needs one more package:

```bash
pip install xlsxwriter
```

```{.python .skip}
report.save("table-1.xlsx")
```

The sheet looks like the table on paper: titles, headings over several columns, lines, colours, indented rows
and notes.

| In the table | In Excel |
|---|---|
| `75.0`, a single number | The number 75, shown as `75.0`. You can add and sort such cells |
| `12 (34.5)`, `<0.001`, `001`, `1,234`, `1-2` | Text, exactly as printed. Excel does not turn it into a date or another number |
| `=A1+1` | Text too. The file has no formulas |
| Page header and footer | Only on the printed page, with the page numbers |
| Sections from `.split_by()` | Below each other on one sheet, each on a page of its own when you print it |

- A long or wide table is one table. The pages of the PDF and `panels=` do not count here.
- If the table has more than 30 rows, the headings stay in view while you scroll.
- The sheet has the paper size and margins of the report. When you print it, it is as wide as one page.
- Excel keeps 15 digits of a number, so a longer one is text.
- Excel shows a number with the decimal mark of your computer, so `75.0` can read `75,0`.

Several reports become several sheets of one file. Each sheet has the name of its first title:

```{.python .skip}
tr.save([demographics, adverse_events, vital_signs], "all.xlsx")
```

With [`tr.one_page()`](figures.md#a-figure-and-a-table-on-one-page), each part of the page is a sheet of its own, with
the titles and notes of the page.

## A table as a picture

A name that ends in `.png` gives a picture that you can put on a slide. It needs one more package:

```bash
pip install pypdfium2
```

```{.python .skip}
report.save("table-1.png")
```

- The picture has 300 dots per inch, and the letters are as large as in the PDF.
- The notes stand directly below the table. A long table is one long picture. The page header, the page
  footer and page numbers are left out.
- A table that is wider than the page is one wide picture.
- Sections with a page of their own stand below each other.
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
        columns={"stat_label": "Statistic", "placebo": "Placebo", "drug_50": "Drug 50"},
    )
    .show_n({"placebo": 86, "drug_50": 96})
    .groups("variable")
)
print(report.frame.head(4))
```

It has one row for each row of the table, and every value is text, as it stands on the page:
after `format=`, `missing=` and the choice of columns. Good to know:

- The names of the columns are the printed labels. A heading above a label stands before it:
  `Active drug | 50 mg`. If two labels are the same, the second one ends with `(2)`.
- A group heading is a row of its own, with its text in the first column. The line of a
  section from `.split_by()` is one too.
- Empty lines, titles, notes and the marks of notes are left out. So are the spaces that put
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

A figure has no printed values, so there `data=` is an error.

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

Use a loop to give each table a file of its own:

```{.python .skip}
for name, report in reports.items():
    report.save(f"out/{name}.rtf", f"out/{name}.pdf")
```

[`tr.save()`](../reference/save_all.md) puts tables and [figures](figures.md) into **one** file, for example
one page for each laboratory test:

```{.python .skip}
tr.save([demographics, adverse_events, vital_signs], "all.docx", "all.pdf")
```

Each table starts on a new page and keeps its own paper, font, titles and notes. The page
numbers go on from table to table. The PDF has a bookmark for each table, made from its titles, so a
reader can click from table to table.

With `data=True`, each table gets a CSV file with its place in the list: `all-1.csv`,
`all-2.csv` and `all-3.csv`. A figure in the list has none.

To put several of them on the **same** page, use
[`tr.one_page()`](figures.md#a-figure-and-a-table-on-one-page). With `data=True`, each table of
that page gets a CSV file too. If you save the page as `page.pdf`, for example, a table that is the
first part gets `page-1.csv`, and one that is the second part gets `page-2.csv`.

## Insert final tables into your own Word document

First finish and review the tables, with [`.save()`](../reference/save.md) as always. When they are
final, one short program inserts them into the article or report.

1. In Word, write a mark on a line of its own where each table belongs, such as `[Table 1]`. Save and
   close the document.
2. Install `python-docx`, which opens and saves Word documents: `pip install python-docx`.
3. Run a program such as this one:

    ```{.python .skip}
    import docx

    document = docx.Document("article.docx")
    demographics.to_docx(document, at="[Table 1]")
    adverse_events.to_docx(document, at="[Table 2]")
    survival_plot.to_docx(document, at="[Figure 1]")
    document.save("article-with-tables.docx")
    ```

`demographics`, `adverse_events` and `survival_plot` are your finished reports. Save the result under
a new name: `article.docx` then keeps its marks, and you can run the program again after a change.

### Keep a finished report for later

A report is a Python object, and `pickle` stores it in a file. `pickle` is part of Python. Store the
report when the table is approved:

```{.python .skip}
import pickle
from pathlib import Path

Path("demographics.pkl").write_bytes(pickle.dumps(demographics))
```

Later, open it in any program: VS Code, Positron, Jupyter or a script. Your data are not read again and
nothing is calculated again, so the numbers are those that were approved:

```{.python .skip}
demographics = pickle.loads(Path("demographics.pkl").read_bytes())
demographics.to_docx(document, at="[Table 1]")
```

Use the same version of `tabreport` for both steps. The file holds the data frame of the report. Open
only `.pkl` files that you or your team wrote, because such a file can run code when it opens.

### How an inserted table looks

Each table is a normal Word table with its titles above and its footnotes below. It takes the width of
the text where it stands, also on a landscape page or in a narrow column. It keeps its own font and
size, whatever the document uses. [Reference page](../reference/to_docx.md).

## Fonts

Font and size depend on where you read the table:

| Where | Font | Size |
|---|---|---|
| PDF, Word, RTF | Courier New | 9 points |
| Notebook, HTML | The system font of the computer | 10 points |
| Journal style, [`tr.journal`](../reference/journal.md) | Times New Roman, in files and on a screen | 10 points |

The system font is the one that the menus of your computer have: San Francisco on a Mac, Segoe UI on
Windows, and for example Ubuntu, Cantarell or Noto Sans on Linux. The numbers of a column stand below
each other in all of them.

To choose another font or size, use [`.page()`](../reference/page.md). Your choice then counts
everywhere, in files and on a screen:

```{.python .skip}
report.page(font="Arial", font_size=8)
```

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
report.page(font="Calibri")
```

- **PDF:** your computer needs the font, as a `.ttf` or `.ttc` file. If it is not there, the PDF stops with
  a message. The reader of the PDF needs nothing.
- **Word:** a reader without the font sees another one, and lines can break at other places. You get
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

You change nothing in your code: `font="Courier New"` finds the free font. If there is none, the
PDF stops with a message that says what to install. Word and RTF files are written without any font.
