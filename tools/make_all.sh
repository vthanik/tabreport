#!/bin/sh
# Make every file of R again that the tests compare with, and say which changed:
#   sh tools/make_all.sh <path of tabular> <path of tblsave>
# Run the tests afterwards. A difference is a change of R, or a fault of this package.
set -eu
R=$(cd "$1" && pwd)
SAVE=$(cd "$2" && pwd)
cd "$(dirname "$0")/.."
NEW=$(mktemp -d)
mkdir -p "$NEW/tests/reference" "$NEW/tests/extra" "$NEW/tests/figures"
cp -R tools "$NEW/tools"
cp tests/figures/wide.png tests/figures/high.jpg "$NEW/tests/figures/"
run() { Rscript "$NEW/tools/$1" "$R" "$2" >"$NEW/$1.txt" 2>&1 || { cat "$NEW/$1.txt"; exit 1; }; }
run make_reference.R "$NEW/tests/reference"
run make_markdown.R "$NEW/tests/reference/markdown.json"
run make_decimals.R "$NEW/tests/reference/decimals.json"
Rscript tools/make_merged.R "$R" "$SAVE" "$NEW/tests/reference" >/dev/null
run make_examples.R "$NEW/tests/examples" &
one=$!
run make_extra.R "$NEW/tests/extra" &
two=$!
run make_figures.R "$NEW/tests/figures" &
three=$!
wait $one && wait $two && wait $three
python3 "$NEW/tools/half_up.py" >/dev/null
# Only the files that the tests read. R also makes tables that have no test here.
git ls-files tests/reference tests/examples tests/extra tests/figures |
  while read -r file; do
    if [ -f "$NEW/$file" ]; then cp "$NEW/$file" "$file"; else echo "R no longer makes $file"; fi
  done
git ls-files tests/reference tests/examples tests/extra tests/figures |
  while read -r file; do [ -f "$NEW/$file" ] || exit 1; done || gone=1
git diff --stat -- tests/reference tests/examples tests/extra tests/figures | tail -1
echo "All files of R, also those without a test: $NEW/tests"
# A file that R no longer makes stays as it was, and its test would say nothing.
exit "${gone:-0}"
