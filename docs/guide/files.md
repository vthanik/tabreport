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
| `.md` | The words of the table, without colours and fonts | GitHub, notes |
| `.html` | One long table without pages | Web pages, e-mail |

All files are made before the first one is written. If something goes wrong while they are
made, your old files stay as they are.

## From a web app

Write to memory and name the format:

```python
import io

import tabular_report as tr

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

[`tr.save()`](../reference/save_all.md) puts tables and [figures](figures.md) into **one** file:

```{.python .skip}
tr.save([demographics, adverse_events, vital_signs], "all.docx", "all.pdf")
```

Each table starts on a new page and keeps its own paper, font, titles and notes. The page
numbers go on from table to table.

## Fonts

The widths of the columns come from a list inside the package, so Word and RTF files need no
font when they are made. A PDF holds its fonts and takes them from your computer. Every Mac
and Windows computer has them. On Linux, install a free set with the same widths:

```bash
apt install fonts-liberation
```
