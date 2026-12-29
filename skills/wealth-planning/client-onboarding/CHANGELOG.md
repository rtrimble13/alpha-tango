# Changelog: client-onboarding

All notable changes to this skill are recorded here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Versions follow Semantic Versioning, with the meaning of MAJOR, MINOR and PATCH for a skill defined in [docs/versioning-and-releases.md](../../../docs/versioning-and-releases.md).

## [Unreleased]

## [0.1.0] - 2026-12-29

### Added

- **`scripts/onboard.py`**, for the [client onboarding SOP](../../../docs/sop/client-onboarding-sop.md):
  - `open` makes a prospect's folder with the next code, and refuses a place inside a repository;
  - `deliver` records each disclosure, and `ready` gives the first day the agreement may be signed, two full business days after the last one;
  - `start` makes the prospect a client only if the disclosures, signatures, identity records and agreement summary are in order;
  - `request` writes one document request, and `status` follows it and the dates promised;
  - `check` runs the nine points of the opening check. It reads the book of record with `pt` and changes nothing in it.
- **Forms** for the firm's disclosures, the agreement summary, the identity record, an account that moves and the reviewer's findings.
- **Section M**, the method: the files, the count of days, what each command refuses, and what the script cannot see.

### Not yet

- The other skills do not read the agreement summary ([alpha-tango#79](https://github.com/rtrimble13/alpha-tango/issues/79)).
- The cost of moving an account is worked out by hand ([alpha-tango#80](https://github.com/rtrimble13/alpha-tango/issues/80)).
- A trial with a real custodian's file.
