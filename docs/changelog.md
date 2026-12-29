# Changes

What is new in the version that you install from GitHub. The newest change is at the top.

## Version 0.1.0 (not finished yet)

- **A 0 from a SAS transport file prints as 0.** `pandas.read_sas()` reads a 0 in an XPT file
  as `5.397605346934028e-79`. Every number that is nearer to 0 than `1e-70` is now 0: in the
  cells, before `format=`, and in the conditions of `rows=` and `cells=`.
- **A half goes up in the example data.** 6 of 96 is now `6 (6.3)` and not `6 (6.2)`, as SAS
  prints it. This changes 6 values in `tr.data` and 4 in the examples of this site.
