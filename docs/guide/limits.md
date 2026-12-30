# What it does not do

- It does not calculate. Counts, percentages and means must be in your data.
- It does not sort. Sort the data frame first, on the numbers and not on the printed
  text: as text, `9 (10.5)` comes after `10 (11.6)`.
- Word and RTF files only name their font. A reader without it sees another one. Courier New, Arial
  and Times New Roman are on every Mac and Windows computer. [Fonts](files.md#fonts).
- A PDF does not print Arabic, Hebrew or Hindi in the right way yet, and has no letters for
  Chinese, Japanese or Korean. You get a warning. Use the Word file for these.
- In Word and RTF files, Word makes the page breaks, unless you use `rows_per_page=`.
  Only then can a page start with the heading of a group and `(continued)`, as in a PDF.
- PDF files have no marks for screen readers. Give readers who need them the Word file.
- Plots are pictures in every file, with 300 dots for an inch. They are not vector
  graphics.
- This is a first version. Names can still change until version 1.0.
