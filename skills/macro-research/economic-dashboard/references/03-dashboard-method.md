# Economic dashboard: Section D (method)

Part of the `economic-dashboard` skill ([SKILL.md](../SKILL.md)).

## Contents

- [D.1 The panels](#d1-the-panels)
- [D.2 What is shown for each series](#d2-what-is-shown-for-each-series)
- [D.3 The status of a series](#d3-the-status-of-a-series)
- [D.4 Counts](#d4-counts)
- [D.5 Composites](#d5-composites)
- [D.6 The release calendar](#d6-the-release-calendar)
- [D.7 Reading the figures with care](#d7-reading-the-figures-with-care)

### D.1 The panels

The members of the leading, coincident and lagging panels are fafnir's classification as of T. The skill never adds, drops or reclassifies one. The classification and its evidence are in `duk macro series CODE --json`.

### D.2 What is shown for each series

| Figure | Where it comes from |
|---|---|
| Value | The latest observation known at T |
| Change | fafnir's `diff`: that observation less the one before it, in the series' units. A daily series' change is over one day, a weekly one's over a week, a quarterly one's over a quarter |
| Year on year | fafnir's `yoy`: a percent change, or a difference in points for a series in percent or percentage points |
| `age_days` | T less `available_on`, computed by the script. This is fafnir's definition, with T as the session |
| Available, vintage source, flags | As served (M.4) |

fafnir computes both changes within one vintage set, so each compares two values as known at T. The script checks that the three reads saw the same value and refuses them if they did not.

### D.3 The status of a series

| `status` | Meaning | In the report |
|---|---|---|
| `known` | The latest observation has a value known at T | Shown |
| `excluded_lag_rule` | Only a lag rule dates the latest observation, so what was published then is not known | Shown as a gap and counted |
| `no_value` | The latest observation has no value: withdrawn, or never published | Shown as a gap, with the last value that was published beside it, labelled |
| `no_observation` | The series has no observation in the range read | Named |

### D.4 Counts

For each panel the script counts the series whose latest change is up, down or zero, and those with no change known. The counts are unweighted and cover only the series served.

They are not a diffusion index, and they do not say whether conditions improved, because some series rise when conditions weaken. Never turn them into a score.

### D.5 Composites

`EI_LEADING`, `EI_COINCIDENT` and `EI_LAGGING` are fafnir's composites **in the Conference Board's style**. They are never the Conference Board's indexes, and the report never calls them that. They are rebased so that 2016 averages 100, in reads as of any date after that year was complete.

- **Vintage.** Each composite is recomputed for every date on which a member gained a vintage. The report shows the vintage read (`realtime_start`) and the method and its version.
- **Change over 12 months.** The script computes `100 × (level ÷ level 12 months earlier − 1)` from two rows of the one read, because fafnir refuses a year-on-year read of a series with no units.
- **An empty latest month.** A month with fewer than half its members has no value. That can happen for the newest month, and it is reported as `no_value`.
- **A lag-rule gap.** In a strict read, a composite whose computation read any lag-rule value is a gap. For an early T, all three usually are.
- **Not available.** If the read fails, report the composites as not yet available, with fafnir's message.

### D.6 The release calendar

The next release is the first date on or after T in fafnir's calendar for a release that publishes the series. The calendar is as fafnir holds it now, and a scheduled date is not a guarantee. It reaches only as far as FRED has published dates, so "not held" is common, above all late in a year. Derived spreads and ratios have no release of their own.

### D.7 Reading the figures with care

- **First prints are revised.** The value known at T is often not the value known today. That is the point of the as-of read, so never correct it.
- **`TOTALSL_PI` has no fixed scale.** FRED restated consumer credit from billions to millions of dollars in its 2025-02-07 vintage, and personal income stayed in billions. The ratio's level is therefore about 1,000 times higher in reads as of later dates. Its changes are sound, because each uses one vintage set. Never compare its level across as-of dates.
- **Quarterly series lag.** GDP and unit labour costs can describe a quarter that ended months before T. The observation date and `age_days` show it.
- **Daily spreads move daily.** A one-day change in a spread says little. Prefer its year-on-year change.
