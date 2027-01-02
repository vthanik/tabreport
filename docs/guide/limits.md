---
description: What tabreport does not do, such as calculating, sorting and Arabic text in a PDF, and what to use instead.
---

# What it does not do

- It does not calculate. Counts, percentages and means must be in your data.
- It does not sort. Sort the data frame first, on the numbers and not on the printed
  text: as text, `9 (10.5)` comes after `10 (11.6)`.
- It does not write into a Word file that exists already. Save the table as a Word file, and copy it from there into your
  document.
- A `.tex` file has no bold cells, no colours, no lines of `.borders()`, no page headers and no page breaks: the article
  sets the page.
  [LaTeX](great-tables.md#latex-for-an-article).
- Word and RTF files only name their font. A reader without it sees another one. Courier New, Arial
  and Times New Roman are on every Mac and Windows computer. [Fonts](files.md#fonts).
- A PDF does not print Arabic, Hebrew or Hindi in the right way yet. You get a warning. Use the
  Word file for these.
- Chinese, Japanese and Korean work in a PDF that is made on a Mac. On Windows and Linux, name a
  font that has these characters, with `.theme(tr.Theme().font("..."))`. Otherwise the PDF shows `?`, and a warning
  names the characters.
- A long table with row groups or indented rows is one Word table for each page, because Word cannot print a label again by
  itself. Lines that you add in Word can then start an extra page. [Page layout](pages.md#a-table-that-is-too-long).
- In an Excel file, two labels side by side over several columns have one line below them, without a gap.
  Excel draws a line only as wide as the cell.
- PDF files have no marks for screen readers. Give readers who need them the Word file.
- In Word and RTF files, a plot is a picture with 300 dots per inch. In a PDF it is made of lines and
  letters, except for a plot with more than 40,000 shapes.
- Long listings need time and memory. On a Mac, 100,000 rows with 6 columns took 36 seconds as a PDF and 6 seconds as
  HTML, and the HTML file had 105 MB. Save a longer listing in parts, for example one file for each treatment.
- This is a first version. Names can still change until version 1.0.
