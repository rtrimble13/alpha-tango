# Changelog: financial-plan

All notable changes to this skill are recorded here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Versions follow Semantic Versioning, with the meaning of MAJOR, MINOR and PATCH for a skill defined in [docs/versioning-and-releases.md](../../../docs/versioning-and-releases.md).

## [Unreleased]

## [0.5.0] - 2026-12-30

A plan file that was valid for 0.4.0 still is.

### Added

- `capacity --extra-years N`: the client's loss limit, the largest lasting loss after which the core goals are paid for in every scenario when they work up to two years longer. A forced early stop is shown apart. Section M.11.
- `capacity --fall`: the earliest year they could stop work after a given lasting fall, in the base case and each scenario.

### Changed

- `capacity` writes `plan-capacity/1.1`. The fields of 1.0 are unchanged.

## [0.4.0] - 2026-12-28

A plan file that was valid for 0.3.0 still is. The new field is optional.

### Added

- The range of the planning return: where the yearly result over ten years would fall nine times in ten, by chance alone. It needs each class's `volatility` in `[rates.planning]`, which `project --ips --cma` takes from the file (M.2).

### Changed

- Rule V5 accepts the firm's set in use to the end of the fourth month after its own, in place of the latest month-end only. The message says until when a set may be used.

## [0.3.0] - 2026-12-25

### Added

- `project --ips --cma`: tests the plan with the IPS's mix, its worst fall and fafnir's returns, without a copy of the plan file, and sets each goal level's result beside the plan's. Section M.12.
- `handover` also writes the inflation, and the entry that cites this plan in the IPS.

## [0.2.0] - 2026-12-23

### Added

- `plan_tool.py capacity` (`plan-capacity/1.0`): the largest permanent loss, in dollars, that still leaves the core goals paid for, in the base case and in each scenario. Section M.11.

### Changed

- Secure, the scenarios, the cover for each earner and capacity use the **cautious return**: the discount rate less the advisory fee and fund costs (Section M.1). Version 0.1.0 used the discount rate with nothing taken off, which was slightly generous. `reconcile` still uses the discount rate, because the balance sheet does.
- `rates.advisory_fee` and `rates.fund_costs` are now required in every plan file, even as 0. `project` reports `cautious` in place of `discount`.

## [0.1.0] - 2026-12-23

### Added

- First version of the skill, for the [financial plan SOP](../../../docs/sop/financial-plan-sop.md).
- `plan_tool.py`, on one plan file (`plan/1.0`): `validate` (rules V1 to V14), `fall`, `project`, `reconcile` against `beans economic npv`, `handover` to `investment-policy`, and `render`.
- The planning return comes from fafnir's capital market assumptions only. Until fafnir holds an approved set, the poor start is not run and no goal is called Secure.
- Sections I (interview), M (method) and R (the plan document).
