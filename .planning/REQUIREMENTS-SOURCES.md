# Requirements sources: watches-calendar

Every path from `git ls-files`, with a verdict. Owner row 268: every file that might hold a requirement is consolidated under .planning/REQUIREMENTS.md.

## Holds requirements
| Path | Rows | Pointer |
|---|---|---|
| index.html | WC-001, WC-002, WC-003, WC-012 | trailing comment |
| privacy.html | WC-004, WC-005, WC-006, WC-007, WC-008, WC-009, WC-010, WC-012, WC-014, WC-015 | trailing comment |

## Holds none
| Path | Reason |
|---|---|
| .planning/REQUIREMENTS.md | the ledger itself |
| .planning/REQUIREMENTS-SOURCES.md | this index |
| CLAUDE.md | working instructions for sessions and agents in this repo; its rules are owner standing orders recorded in Project Gates (ENFORCEMENT-TABLE, REL-14) and none is a requirement of the home page or privacy policy |
| .planning/BRANCH-CONSOLIDATION-2026-12-23.md | what each unmerged branch held on 2026-12-23; a record, it states no requirement of the product |
| scripts/cloud-test.sh | code: runs every check a cloud session can run; its rule is in CLAUDE.md |
| scripts/push-gate.sh | code: runs the tests before a push to main and records a pass for the exact code; its rule is in CLAUDE.md |
| scripts/claude-push-hook.sh | code: refuses a push to main that has no recorded pass; called from .claude/settings.json |
| scripts/front-door.sh | code: runs the project's own Gates check and refuses anything new or worse than the debt on record; called by scripts/push-gate.sh; its rule is in CLAUDE.md |
| scripts/row-gate.py | code: judges a tick of a ledger row against its proof; run by scripts/push-gate.sh; its rule is in CLAUDE.md under "Before a row is ticked" and its words restate that standard rule |
| scripts/gate-walks.sh | code: walks again what a change made stale; run by scripts/push-gate.sh; its rule is in CLAUDE.md |
| scripts/test_push_gate.py | code: the push gate kit's test of the gate itself, run over throwaway repositories; its rule is in CLAUDE.md; justified: its words restate the standard rule, not new work |
| .claude/settings.json | code: session settings: the one hook that calls scripts/claude-push-hook.sh |
| LICENSE | the all-rights-reserved licence text; it states no requirement of the product |
| .planning/PRODUCT-FLOW.md | says which rows carry each journey; justified: it restates rows, it states no new requirement |
| docs/vision/README.md | a pointer only: says where the owner's vision lives and that no standalone vision file is written yet; it reproduces nothing and states no requirement |
| docs/release-checklist.md | owner checklist draft for WC-002; it points at the ledger row and states no new requirement of the product |
| docs/oauth-verification.md | draft submission text for WC-009, restating privacy.html; it states no new requirement of the product |
| docs/evidence/index-360-light.png | full-page screenshot evidence for WC-012 (360px, light); an image, it states no requirement of the product |
| docs/evidence/index-360-dark.png | full-page screenshot evidence for WC-012 (360px, dark); an image, it states no requirement of the product |
| docs/evidence/index-1280-light.png | full-page screenshot evidence for WC-012 (1280px, light); an image, it states no requirement of the product |
| docs/evidence/index-1280-dark.png | full-page screenshot evidence for WC-012 (1280px, dark); an image, it states no requirement of the product |
| docs/evidence/privacy-360-light.png | full-page screenshot evidence for WC-012 (360px, light); an image, it states no requirement of the product |
| docs/evidence/privacy-360-dark.png | full-page screenshot evidence for WC-012 (360px, dark); an image, it states no requirement of the product |
| docs/evidence/privacy-1280-light.png | full-page screenshot evidence for WC-012 (1280px, light); an image, it states no requirement of the product |
| docs/evidence/privacy-events-360-light.png | full-page screenshot evidence for WC-012 (privacy.html#events, 360px, light, target card highlighted); an image, it states no requirement of the product |
| docs/evidence/privacy-events-360-dark.png | full-page screenshot evidence for WC-012 (privacy.html#events, 360px, dark, target card highlighted); an image, it states no requirement of the product |
| docs/evidence/privacy-events-1280-light.png | full-page screenshot evidence for WC-012 (privacy.html#events, 1280px, light, target card highlighted); an image, it states no requirement of the product |
| docs/evidence/privacy-events-1280-dark.png | full-page screenshot evidence for WC-012 (privacy.html#events, 1280px, dark, target card highlighted); an image, it states no requirement of the product |
| docs/evidence/privacy-1280-dark.png | full-page screenshot evidence for WC-012 (1280px, dark); an image, it states no requirement of the product |
| favicon.svg | the site icon, the app mark as an SVG; it states no requirement of the product |
| site.css | the one shared stylesheet of both pages (tokens, links, layout); it styles the promises, states none |
| test/pages.test.js | the page checks for WC-001, WC-003, WC-010, WC-011 and WC-012; it enforces rows, does not state them |
| test/ledger.test.js | the self-check; it enforces rows, does not state them |

## Excluded (generated, vendored or third-party)
None. This repo has no generated, vendored or third-party files.

## Decisions with no file
WC-011 comes from the git history (c2f630c), not a file.
