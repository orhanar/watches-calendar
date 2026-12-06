# Requirements: watches-calendar

Release-blocking ledger (owner rows 258/259/267/268/273). Every row blocks release until ticked with read-back evidence beside it. Nothing is ticked yet.

Row shape: `- [ ] ID: text. Source: file:line. Surface: <screen/CLI/job, or backend-only: reason>. Check: <named test or gate, or planned: <check>>`

This repo holds only the two public pages for the Google OAuth consent screen. The Apple Watch app itself is not in this repo; rows about its behaviour are promises made on these pages that the app must keep.

- [ ] WC-001: The public home page states the app is a personal Apple Watch app that shows and edits its owner's own Google Calendar. Source: index.html:4. Surface: public web page index.html, read by Google OAuth reviewers and the owner. Check: planned: node --test test/ledger.test.js asserts the sentence is present, plus a read-back of the live GitHub Pages URL.
- [ ] WC-002: The app is not sold, not listed in any store and not offered to anyone else. Source: index.html:4. Surface: backend-only: a distribution constraint on the Watch app, no screen; the page only states it. Check: planned: release checklist confirms no App Store or TestFlight public listing exists.
- [ ] WC-003: The home page links to the privacy policy. Source: index.html:5. Surface: public web page index.html. Check: planned: link check that privacy.html resolves from index.html (test/ledger.test.js).
- [ ] WC-004: The app reads and writes calendar events only through the Google Calendar API, only for the signed-in account, only to show and edit them on the owner's Watch. Source: privacy.html:5. Surface: Watch app calendar list and event edit screens (app repo, not here). Check: planned: Watch walk as owner, create, edit and read back one event on the real Google account.
- [ ] WC-005: Events are cached on the Watch itself. Source: privacy.html:6. Surface: backend-only: on-device cache of the Watch app, observable as events showing offline. Check: planned: Watch walk with the phone offline shows cached events.
- [ ] WC-006: The sign-in token is kept in the Watch's Keychain. Source: privacy.html:6. Surface: backend-only: credential storage in the Watch app, no screen. Check: planned: app-repo test that the token is read from and written to the Keychain and to no other store.
- [ ] WC-007: No data is sent to any server other than Google's; nothing is shared, sold or used for advertising. Source: privacy.html:7. Surface: backend-only: network behaviour of the Watch app. Check: planned: network capture during the walk shows only Google hosts.
- [ ] WC-008: Signing out, or removing access at myaccount.google.com/permissions, stops all access. Source: privacy.html:8. Surface: Watch app sign-out control (app repo, not here). Check: planned: Watch walk signs out, then a calendar call fails; revoke at Google, then a call fails.
- [ ] WC-009: Use of information received from Google APIs adheres to the Google API Services User Data Policy, including the Limited Use requirements. Source: privacy.html:9. Surface: public web page privacy.html. Check: planned: Google OAuth verification or testing-mode review recorded in this file.
- [ ] WC-010: The privacy page links back to the home page. Source: privacy.html:10. Surface: public web page privacy.html. Check: planned: link check (test/ledger.test.js).
- [ ] WC-011: Commit c2f630c "No email on the public page": no email address appears on any public page. Source: git log c2f630c (decision, no file line). Surface: public web pages. Check: planned: test/ledger.test.js fails if an email-shaped string appears in a page.
- [ ] WC-012: Both pages follow the system dark and light colour scheme and are readable at phone width. Source: index.html:2 and privacy.html:2. Surface: public web pages. Check: planned: Playwright screenshot at phone width in light and dark.
- [ ] WC-013: Release gate: this ledger, REQUIREMENTS-SOURCES.md and the self-check test stay green; no unticked row ships. Source: owner rows 258/259/267/268/273 (coordinator brief 2026-12-06). Surface: backend-only: a repo gate. Check: node --test test/ledger.test.js.
