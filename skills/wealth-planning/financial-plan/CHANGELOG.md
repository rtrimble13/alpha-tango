# Changelog: financial-plan

All notable changes to this skill are recorded here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Versions follow Semantic Versioning, with the meaning of MAJOR, MINOR and PATCH for a skill defined in [docs/versioning-and-releases.md](../../../docs/versioning-and-releases.md).

## [Unreleased]

## [0.1.0] - 2026-12-23

### Added

- First version of the skill, for the [financial plan SOP](../../../docs/sop/financial-plan-sop.md).
- `plan_tool.py`, on one plan file (`plan/1.0`): `validate` (rules V1 to V14), `fall`, `project`, `reconcile` against `beans economic npv`, `handover` to `investment-policy`, and `render`.
- The planning return comes from fafnir's capital market assumptions only. Until fafnir holds an approved set, the poor start is not run and no goal is called Secure.
- Sections I (interview), M (method) and R (the plan document).
