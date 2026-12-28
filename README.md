# tabular-report

Give it a data frame or a `great_tables` table. It lays the table out on pages and saves
it as PDF, Word, RTF and Markdown.

```python
import tabular_report as tr

(
    tr.Report(tr.data.demographics(), columns=["stat_label", "placebo", "drug_50"])
    .title("Demographics")
    .groups("variable")
    .save("demo.pdf", "demo.docx", "demo.rtf")
)
```

**[See the website](https://vthanik.github.io/tabular-report/)** for a start guide, 60 examples and the reference.

It is a first version and not on PyPI yet. Install it from GitHub:

```sh
pip install "tabular-report[great-tables] @ git+https://github.com/vthanik/tabular-report"
```

## Work on the package

- **Website:** run `python tools/build_site.py`, then open `site/_site/index.html`. This
  needs [Quarto](https://quarto.org). The build runs every example, and stops at the
  first error.
- **Tests:** `pytest -n 6`.
