# Equity screening: Section Q (quality-assurance checklist)

Part of the `equity-screening` skill ([SKILL.md](../SKILL.md)). Complete every item before writing the report (Phase 6). An item that does not apply is marked "n/a" with the reason.

## Q. Checklist

**Scope and date**

- [ ] The mode is bottom-up, and any planned mode the user asked for is named as not yet available.
- [ ] The as-of date requested and the one resolved are both stated. A month-end served for another date says so.
- [ ] fafnir's version (3.11.0 or later) and the route (MCP or duk) are recorded.

**Point in time**

- [ ] No filter or sort used `dq_open_flags`, `feed_frozen_on` or `delisted_date` on a past date.
- [ ] A past-date screen used `exclude_estimated`, or the report says why not.
- [ ] No dead issuer was removed by a filter on today's status.
- [ ] The report says that classification is today's.

**The screen**

- [ ] Every filter, direction, weight, group and bound is in the Parameter Register with its rationale (S.1, S.3).
- [ ] The currency-mismatch policy (S.2) matches the factors used, and its count is reported.
- [ ] Financial Services was handled as S.1 says, and the report says how.
- [ ] Every factor column is fafnir's, cited (2.3.3). None was recomputed except by an S.2 conversion, which is tagged.

**Data**

- [ ] The funnel (T-2) is complete, with NULL removals counted apart.
- [ ] A ranked screen scored the whole cross-section. `truncated` was false, or duk exported it.
- [ ] Each ranked factor's coverage is reported, and any under 60% is addressed (Phase 4).
- [ ] Groups under the minimum are listed. Their rows are unscored, not zero.
- [ ] Every shortlisted name with open DQ flags was checked with `dq_summary`, and the outcome recorded (T-5).
- [ ] No shortlisted name has `feed_frozen_on` set (today's screen).

**Computation**

- [ ] Every z-score, composite, decile and rank came from `scripts/screen_calc.py`, whose command line, inputs and outputs are saved.
- [ ] A re-run of the script on the saved files reproduces T-3.
- [ ] Nothing in `scored.csv` was edited by hand.

**Report**

- [ ] Headings and tables follow R.1 and R.3. The hand-off (T-6) names each security as `sid:<id>` at the resolved as-of date.
- [ ] The JSON summary validates against R.6. `generator.version` was read from SKILL.md, not from memory.
- [ ] The language is neutral (R.8), and the disclaimer (R.1, §10) closes the report.
