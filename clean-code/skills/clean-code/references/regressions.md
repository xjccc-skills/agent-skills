# Regressions

Hold dependencies fixed. Reset inputs and state for the original, each
edit, interacting edits and the full diff. Record expectations separately.
Trace each implementation in order through branches, intermediate
values, early exits and effects to the actual return. Keep even wrong
outputs. Verify protected state on rejection.

Compare each variant to the contract. Only a prior pass can regress.
Separate old defects and fixes. Try adjacent cases, types, ties, exceptions
and edits that mask errors. Recompute current outputs independently from
raw inputs. Match each reported value and supporting example to the
same case and variant. Check omissions and extras separately, including
joint changes. Distinguish observations from predictions. Withhold
readiness for missing or conflicting evidence.
