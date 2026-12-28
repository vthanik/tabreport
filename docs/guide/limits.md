# What it does not do

- It does not calculate. Counts, percentages and means must be in your data.
- It does not sort. Sort the data frame first, on the numbers and not on the printed
  text: as text, `9 (10.5)` comes after `10 (11.6)`.
- It has three fonts: Courier New, Arial and Times New Roman. A `great_tables` table with
  another font is saved with the nearest of them.
- A PDF does not print Arabic, Hebrew or Hindi in the right way yet, and has no letters for
  Chinese, Japanese or Korean. You get a warning. Use the Word file for these.
- In Word and RTF files, Word makes the page breaks. Only a PDF knows where its pages end.
- PDF files have no marks for screen readers. Give readers who need them the Word file.
- Each file holds one table. Figures, and several tables in one file, are planned.
- This is a first version. Names can still change until version 1.0.
