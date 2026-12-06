# Requirements sources: watches-calendar

Every path from `git ls-files`, with a verdict. Owner row 268: every file that might hold a requirement is consolidated under .planning/REQUIREMENTS.md.

## Holds requirements
| Path | Rows | Pointer |
|---|---|---|
| index.html | WC-001, WC-002, WC-003, WC-012 | trailing comment |
| privacy.html | WC-004, WC-005, WC-006, WC-007, WC-008, WC-009, WC-010, WC-012 | trailing comment |

## Holds none
| Path | Reason |
|---|---|
| .planning/REQUIREMENTS.md | the ledger itself |
| .planning/REQUIREMENTS-SOURCES.md | this index |
| test/ledger.test.js | the self-check; it enforces rows, does not state them |

## Excluded (generated, vendored or third-party)
None. This repo has no generated, vendored or third-party files.

## Decisions with no file
WC-011 comes from the git history (c2f630c), not a file.
