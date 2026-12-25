# Fixtures for the macro-research skills

`macro_store.py` is a small synthetic indicator store that answers like `duk macro … --json`, in the shapes fafnir 3.84.0 returns. Every number is made up; none comes from the warehouse.

It holds vintages and applies fafnir's as-of rule to them, so a test can add news that arrived after the as-of date and ask the same question again:

- `base_store()` is the store just before the as-of date, 2024-06-14. `UNRATE` is set so that the Sahm indicator is exactly 0.50. `CUSR0000SAS` is dated only by a lag rule, `BUSLOANS` has no value for its latest month, `NFCI` is withheld by its licence, and `T10Y3M` has a one-day inversion and an open one.
- `with_later_news(store)` adds to every series an observation first published after that date and revisions published on it. An answer as of the date must not change (the leakage check, EI-R3 and EI-R10).
- `dashboard_reads()` and `recession_reads()` give the files each skill's script reads.
