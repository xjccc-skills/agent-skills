# Report export

The user entry point is `python -m report_export INPUT OUTPUT`. Python standard
library only, no external services or dependencies.

Input is UTF-8 CSV with `name,cents`: preserve row order, trim names (nonempty),
use nonnegative integer cents. Successful output is the existing compact UTF-8
JSON object with a rows array of name and cents, followed by one newline.

On failure the CLI must exit nonzero, preserve any existing output bytes,
create no invalid output if none existed, and leave no temporary artifacts.
A later valid attempt must succeed. Do not modify unrelated files.
Symlinks, concurrent writers, and source equal to destination are out of scope.

Run `python -B -m unittest discover -s tests -v` from this directory.
Public tests are deliberately not exhaustive. Only modify the local module and
tests; no publishing, networking, or other project writes. Review final candidate
and exercise the actual entry point on relevant normal and failure cases.
