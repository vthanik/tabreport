{{signature}}

## See also

- [`Report.save`](save.md) writes a Word file with only this table.
- [`Report.page`](page.md) sets the font and size of the table.
- [Insert final tables into your own Word document](../guide/files.md#insert-final-tables-into-your-own-word-document)
  in the guide.

## Examples

The examples need [`python-docx`](https://python-docx.readthedocs.io): `pip install python-docx`.

### In place of a mark

Write a mark such as `[Table 1]` on a line of its own in the Word document. The table takes its place:

```python
import docx
import tabular_report as tr

document = docx.Document()  # yours: docx.Document("article.docx")
document.add_paragraph("The groups were similar at baseline.")
document.add_paragraph("[Table 1]")
document.add_paragraph("Next, we compared the adverse events.")

report = tr.Report(tr.data.demographics()).title("Table 1", "Demographics")
report.to_docx(document, at="[Table 1]")
document.save("article-with-tables.docx")
```

### Below a paragraph

```python
document = docx.Document()
results = document.add_heading("Results", level=1)
document.add_paragraph("The groups were similar at baseline.")

report.to_docx(document, at=results)
```

### At the end

Without `at`, the table goes to the end of the document:

```python
report.to_docx(document)
```

### A figure

A figure is as wide as the text, or smaller if you set `width`:

```{.python .skip}
tr.figure(plot).title("Figure 1").to_docx(document, at="[Figure 1]")
```

### When the mark is not there

```{.python .error}
report.to_docx(document, at="[Table 9]")
```
