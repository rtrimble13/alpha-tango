# Architecture decision records

Decisions that shape this repository or a domain in it, each with its context, the alternatives weighed and its consequences. Read the relevant record before redesigning what it decided. To change a decision, write the next record and mark the old one superseded; do not edit an accepted record's decision.

| ADR | Decision |
|---|---|
| [0001](0001-record-architecture-decisions.md) | Record architecture decisions in this log |
| [0002](0002-factor-analysis-domain.md) | A `factor-analysis` domain: six analysis skills on fafnir's factor data, with the factor math in fu and the operations skills in fu and fafnir |
| [0003](0003-macro-research-domain.md) | A `macro-research` domain: three analysis skills on fafnir's point-in-time economic indicators, read only through `duk macro`, never forecasting and with no recession probit, with storage in fafnir and estimation in fu (accepted at Gate B, 2026-12-06) |
| [0004](0004-risk-and-forecasting-domain.md) | A `risk-and-forecasting` domain: four skills that read fafnir's stored forecasts, recompute none of them, and say where they came from |
| [0005](0005-portfolio-management-domain.md) | A `portfolio-management` domain whose skills present portable's figures and compute none of them; first skill `portfolio-analytics`, with accounts reported in absolute terms (accepted 2026-12-21) |
| [0006](0006-portfolio-optimization-skill.md) | A `portfolio-optimization` skill that chooses portable's `po` runs from the IPS, computes nothing, and withholds a proposal worse than not trading; `rebalancing` becomes its Task 2 (accepted 2026-12-21) |
| [0007](0007-investment-policy-skill.md) | An `investment-policy` skill that writes the IPS as an `ips/1.0` TOML file, renders it as Markdown, HTML and PDF, measures its SAA with portable and leaves every figure but the required return to portable (accepted) |
| [0008](0008-standard-operating-procedures.md) | Standard operating procedures live in `docs/sop/`, set policy, sequence and approvals, and the skills follow them (accepted) |
| [0009](0009-wealth-planning-domain.md) | A `wealth-planning` domain and a `financial-plan` skill, which computes its own projection until beans can, checked against beans and the IPS skill (accepted) |
| [0010](0010-risk-management-domain.md) | A `risk-management` domain and a `market-risk` skill: portable's `risky` figures as a standard report, stand-ins named by the owner, and options left out of volatility and value at risk (proposed) |

The format, the numbering and what belongs here are set by [ADR 0001](0001-record-architecture-decisions.md).
